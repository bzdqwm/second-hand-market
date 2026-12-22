"""联网搜索插件（Step 19）：Bing 国内站的 RSS 出口。

为什么是 Bing 而非 DuckDuckGo / Google：
    本机实测 —— DuckDuckGo 超时、Google 连接失败，只有 cn.bing.com 和百度能通。
    只用国内源。

为什么走 RSS 而非抓 HTML：
    1. 返回纯 XML，不用写脆弱的 DOM 选择器，站点改版也不会一改就崩；
    2. 不需要 API key，也不用躲反爬；
    3. 摘要字段直接可用。

## 三道防线（都是被真实问题打出来的）

**① 相关性校验**
    Bing 被限流时**不会报错**，而是返回 200 + 一堆随机热门内容
    （实测：查「艾尔登法环 配置要求」返回过 B站下载器、WinRAR 对比、小说网站）。
    这种情况比报错更危险——报错会被 catch 住，假结果会被当成真资料喂给 LLM。
    所以必须校验：查询词的核心 token 在结果里出现过才算有效。

**② 冷却**
    限流是「越请求越严重」的正反馈。连续失败 3 次就冷却 3 分钟不请求，
    避免开发调试时把自己彻底封死。

**③ 缓存**
    同一个查询 10 分钟内复用结果。开发阶段反复测同一个词，不值得每次都打真实请求。

## 关于中文查询质量（实测结论，写代码时别忘）

    Bing 对「名词 + 名词」友好，对问句 / 口语很差。
    「艾尔登法环 配置要求」→ 3 条全相关；
    「艾尔登法环 60帧 需要什么显卡」→ 艾尔（星际争霸的行星）、艾尔之光… 全错。
    所以调用前必须先让 LLM 改写成名词短语（见 services/guide.py 的 parse 节点）。
"""

from __future__ import annotations

import logging
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import httpx

log = logging.getLogger("market.websearch")

BING_RSS = "https://cn.bing.com/search"

# 单次搜索超时。给 6 秒：实测正常响应 0.5~2 秒，超过 6 秒基本就是网络有问题了
SEARCH_TIMEOUT = 6.0

# 每条结果的摘要上限。全文塞进 prompt 又贵又稀释注意力
SNIPPET_MAX = 300

# 每次最多取几条。3 条是设计文档定的（喂给 LLM 的「最符合的三条」）
DEFAULT_LIMIT = 3

# 浏览器 UA。不带 UA 时 Bing 偶尔返回精简版页面
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# XML 里可能夹带的控制字符（0x00-0x08 等），ElementTree 遇到会直接抛错
_CTRL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

# ---- 相关性校验参数 ----
# 查询 token 至少这么长才参与比对。单字（「的」「了」）噪声太大
MIN_TOKEN_LEN = 2
# 命中率低于这个值判定为「结果不相关」。
# 因为 token 用的是 2 字前缀（比较宽松），阈值就要相应提高：
# 查「吉他效果器 卡农接口 XLR」却只返回「吉他（弹拨乐器）」时，
# tokens 是「吉他」「卡农」「XL」，只命中 1 个 = 33%，这种明显是废结果。
# 而「艾尔登法环 配置要求」正常返回时 tokens「艾尔」「配置」两个都能命中 = 100%。
MIN_RELEVANCE = 0.5

# ---- 冷却参数 ----
FAIL_THRESHOLD = 2          # 连续失败几次开始冷却（原 3，实测限流后没必要多打一轮）
COOLDOWN_SECONDS = 180      # 冷却时长

# ---- 缓存参数 ----
CACHE_TTL = 600             # 10 分钟

# 模块级状态。单进程单 worker 够用；多 worker 时每个进程各自计数，无害
_cooldown_until = 0.0
_consecutive_fails = 0
_cache: dict[str, tuple[float, SearchResult]] = {}


@dataclass
class SearchHit:
    """一条搜索结果。"""

    title: str
    link: str
    snippet: str


@dataclass
class SearchResult:
    """一次搜索的完整结果。

    ok=False 表示这次没拿到**可用**内容（超时/空/解析失败/被限流返回假结果），
    reason 里给人看的原因，调用方据此决定是否降级到 L1。

    fatal 表示「这条挂了，后面的也别试了」：
        超时、网络错误、被限流、冷却中 → 整个搜索源不可用，继续打只是白等。
        没搜到结果、解析失败 → 可能只是这个词本身没内容，换条 query 还有戏。
    """

    ok: bool
    query: str
    hits: list[SearchHit] = field(default_factory=list)
    reason: str = ""
    elapsed_ms: int = 0
    relevance: float = 0.0
    from_cache: bool = False
    fatal: bool = False

    @property
    def text(self) -> str:
        """把结果拼成喂给 LLM 的纯文本。"""
        if not self.hits:
            return ""
        blocks = []
        for i, h in enumerate(self.hits, 1):
            line = f"[{i}] {h.title}"
            if h.snippet:
                line += f"\n{h.snippet}"
            blocks.append(line)
        return "\n\n".join(blocks)


def _clean(text: str | None) -> str:
    """去掉 XML 里不该出现的控制字符，并压掉多余空白。"""
    if not text:
        return ""
    text = _CTRL_CHARS.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokens(query: str) -> list[str]:
    """把查询拆成用于比对的 token。

    中文没有空格分词，这里按空格切后取**前 2 个字**做前缀匹配。

    为什么是 2 字而不是 4 字：4 字太严——查「吉他效果器 卡农接口」时，
    正常结果标题往往只写「吉他（弹拨乐器）」，4 字前缀「吉他效果」反而匹配不上，
    把好结果误判成限流。2 字前缀能容忍这种省略。

    误判风险怎么控：靠下面的覆盖率阈值。2 字前缀确实更宽松
    （「配置」能匹配「配置文件」），所以要求一半以上的 token 都命中才算有效。
    """
    out = []
    for raw in re.split(r"[\s,，、。]+", query):
        raw = raw.strip()
        if len(raw) >= MIN_TOKEN_LEN:
            out.append(raw[:2])
    return out


def _relevance(query: str, hits: list[SearchHit]) -> float:
    """算查询词的覆盖率（0~1）。

    这是识别「被限流返回假结果」的核心手段：
    查「艾尔登法环 配置要求」却返回 B站下载器，覆盖率会是 0。

    但**判定合格不只靠这个比例**——见 `_is_relevant`。
    这里只负责算分，判据在下面单独写，因为「几个 token 算够」比「比例多少」更准确。
    """
    tokens = _tokens(query)
    if not tokens:
        return 1.0

    blob = " ".join(h.title + " " + h.snippet for h in hits)
    hit = sum(1 for t in tokens if t in blob)
    return hit / len(tokens)


def _is_relevant(query: str, hits: list[SearchHit], ratio: float) -> bool:
    """判断结果是否真的对得上查询。

    为什么不用「覆盖率 >= 某比例」：实测会放过垃圾。
    查「吉他效果器 卡农接口」返回吉他百科时，tokens 是「吉他」「卡农」，
    覆盖率正好 50%，按比例判就通过了——但「卡农接口」这个真正的需求词压根没出现。

    改成按 token 个数算「至少要几个命中」：
        1 个 token → 必须命中（查「RTX4060」结果里必须有 RTX）
        2 个 token → 必须全中（少一个就是缺了半个需求）
        3 个以上   → 至少中 2 个（容忍长查询里的修饰词搜不到）
    """
    tokens = _tokens(query)
    if not tokens:
        return True

    blob = " ".join(h.title + " " + h.snippet for h in hits)
    hit = sum(1 for t in tokens if t in blob)

    if len(tokens) == 1:
        need = 1
    elif len(tokens) == 2:
        need = 2
    else:
        need = 2

    ok = hit >= need
    if not ok:
        log.debug(
            "相关性不足：query=%s tokens=%s 命中=%s/%s 需要=%s",
            query[:30], tokens, hit, len(tokens), need,
        )
    return ok


def _parse_rss(xml_text: str, limit: int) -> list[SearchHit]:
    """解析 Bing 的 RSS。

    RSS 结构是 `rss > channel > item*`，item 里取 title/link/description。
    任何一环缺失都只是少一条结果，不该让整次搜索失败——所以逐字段容错。
    """
    root = ET.fromstring(_clean(xml_text))

    channel = root.find("channel")
    if channel is None:
        return []

    hits: list[SearchHit] = []
    for item in channel.findall("item"):
        if len(hits) >= limit:
            break

        title = _clean(item.findtext("title"))
        link = _clean(item.findtext("link"))
        snippet = _clean(item.findtext("description"))

        if not title:
            continue
        if len(snippet) > SNIPPET_MAX:
            snippet = snippet[:SNIPPET_MAX] + "…"

        hits.append(SearchHit(title=title, link=link, snippet=snippet))

    return hits


def _cooling_down() -> float:
    """还在冷却期就返回剩余秒数，否则 0。"""
    remaining = _cooldown_until - time.monotonic()
    return max(0.0, remaining)


def _record_fail() -> None:
    global _consecutive_fails, _cooldown_until
    _consecutive_fails += 1
    if _consecutive_fails >= FAIL_THRESHOLD:
        _cooldown_until = time.monotonic() + COOLDOWN_SECONDS
        log.warning(
            "联网搜索连续失败 %s 次，冷却 %s 秒",
            _consecutive_fails, COOLDOWN_SECONDS,
        )


def _record_ok() -> None:
    global _consecutive_fails, _cooldown_until
    _consecutive_fails = 0
    _cooldown_until = 0.0


def reset_state() -> None:
    """清空冷却和缓存。测试用，生产没人调。"""
    global _consecutive_fails, _cooldown_until
    _consecutive_fails = 0
    _cooldown_until = 0.0
    _cache.clear()


async def search(query: str, limit: int = DEFAULT_LIMIT) -> SearchResult:
    """按查询词搜一次，返回前 limit 条。

    **永不抛异常**。任何失败都返回 ok=False，由调用方降级。
    """
    query = (query or "").strip()
    if not query:
        return SearchResult(ok=False, query="", reason="查询词为空")

    # ---- 缓存 ----
    cached = _cache.get(query)
    if cached:
        ts, result = cached
        if time.monotonic() - ts < CACHE_TTL:
            result.from_cache = True
            return result

    # ---- 冷却 ----
    wait = _cooling_down()
    if wait > 0:
        return SearchResult(
            ok=False, query=query, fatal=True,
            reason=f"搜索源冷却中，还需 {int(wait)} 秒",
        )

    started = time.monotonic()
    params = {"q": query, "format": "rss"}

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(SEARCH_TIMEOUT),
            headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"},
            follow_redirects=True,
        ) as client:
            resp = await client.get(BING_RSS, params=params)
            resp.raise_for_status()
            xml_text = resp.text
    except httpx.TimeoutException:
        ms = int((time.monotonic() - started) * 1000)
        _record_fail()
        log.warning("联网搜索超时：query=%s 耗时=%s ms", query[:30], ms)
        return SearchResult(ok=False, query=query, fatal=True, reason="搜索超时", elapsed_ms=ms)
    except Exception as exc:  # noqa: BLE001 - 任何网络异常都不该冒泡
        ms = int((time.monotonic() - started) * 1000)
        _record_fail()
        log.warning("联网搜索失败：query=%s err=%s", query[:30], exc)
        return SearchResult(ok=False, query=query, fatal=True,
                            reason=f"搜索失败：{exc}", elapsed_ms=ms)

    try:
        hits = _parse_rss(xml_text, limit)
    except ET.ParseError as exc:
        ms = int((time.monotonic() - started) * 1000)
        _record_fail()
        log.warning("联网搜索解析失败：query=%s err=%s", query[:30], exc)
        # 解析失败不算致命：可能只是这一条 query 返回了奇怪的东西
        return SearchResult(ok=False, query=query, reason="结果解析失败", elapsed_ms=ms)

    ms = int((time.monotonic() - started) * 1000)
    if not hits:
        _record_fail()
        # 没搜到也不致命：换条 query 可能就有了
        return SearchResult(ok=False, query=query, reason="没有搜到结果", elapsed_ms=ms)

    # ---- 相关性校验：识别「被限流返回假结果」 ----
    rel = _relevance(query, hits)
    if not _is_relevant(query, hits, rel):
        _record_fail()
        log.warning(
            "联网搜索结果不相关，判定被限流：query=%s 覆盖率=%.2f 首条=%s",
            query[:30], rel, hits[0].title[:40],
        )
        # 限流是搜索源整体状态，不是这条 query 的问题，后面的别再试了
        return SearchResult(
            ok=False, query=query, elapsed_ms=ms, relevance=rel, fatal=True,
            reason=f"结果与查询不相关（覆盖率 {rel:.0%}），疑似被限流",
        )

    _record_ok()
    result = SearchResult(
        ok=True, query=query, hits=hits, elapsed_ms=ms, relevance=rel,
    )
    _cache[query] = (time.monotonic(), result)

    log.info(
        "联网搜索：query=%s 命中=%s 条 覆盖率=%.2f 耗时=%s ms",
        query[:30], len(hits), rel, ms,
    )
    return result


async def search_many(queries: list[str], limit_each: int = DEFAULT_LIMIT) -> list[SearchResult]:
    """逐条搜索。

    为什么串行不并发：Bing 对短时间内的批量请求限流更严，
    并发几条反而更容易被挡。查询词本来就只有 1~3 条，串行总耗时也能接受。

    ## 为什么加了「致命失败就停」

    以前不管成功失败，3 条 query 全打一遍。被限流的时候，3 条全是 200 OK
    但内容不相关——每条都要等一次完整的 HTTP 往返（含 TLS 握手），
    实测 0.7 秒一条，三条就是 2 秒多，而且拿回来的东西一句都用不上。

    限流、超时、网络错误是**搜索源整体状态**，不是某条 query 的问题，
    继续打后面几条纯属白等。只有「没搜到结果」「解析失败」这两种
    可能只是这条 query 本身没内容，值得换下一条再试。
    """
    results: list[SearchResult] = []
    for q in queries:
        r = await search(q, limit=limit_each)
        results.append(r)
        if r.fatal:
            log.info("联网搜索致命失败，放弃剩余 %d 条查询", len(queries) - len(results))
            break
    return results


def build_summary(results: list[SearchResult], max_chars: int = 1000) -> str:
    """把多次搜索的结果合并成一段给 LLM 的参考文本。

    有总长度上限：几篇文章全文塞进去会挤掉真正重要的上下文。
    """
    parts = []
    total = 0
    for r in results:
        if not r.ok:
            continue
        block = f"【关于「{r.query}」】\n{r.text}"
        if total + len(block) > max_chars:
            block = block[: max_chars - total]
        parts.append(block)
        total += len(block)
        if total >= max_chars:
            break
    return "\n\n".join(parts)
