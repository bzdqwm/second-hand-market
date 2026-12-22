"""LangGraph 编排：五节点（parse → search → decide → relax → answer）。

## 为什么从 services/guide.py 搬到这里

原来 948 行塞在一个文件：提示词、数据模型、检索逻辑、图组装全挤在一起。
改一句提示词得翻过 700 行，而且分不清「这次改的是措辞还是逻辑」。

拆分后的边界：
    prompts/        提示词（改措辞只动这里）
    schemas.py      LLM 结构化输出模型
    guide_graph.py  图 + 节点 + 检索编排（就是本文件）

## 这个文件里都是什么

    常量          ENOUGH_COUNT / MIN_SIM / RECALL_TOP_K / MAX_RELAX …
    Candidate     候选商品（只有 Python 侧能拿到的字段）
    GuideState    图的状态
    _llm/_emit    LLM 客户端 + 事件推送
    节点 1~5      parse / search / decide / relax / answer
    辅助          _judge / _vector_recall / _extract_clues / _split_tiers …
    build_graph   图组装（带缓存）
    run_guide     对外入口
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import math
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.core.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT
from app.chains.prompts.answer import ANSWER_PROMPT
from app.chains.prompts.judge import EXTRACT_PROMPT, JUDGE_PROMPT
from app.chains.prompts.parse import PARSE_PROMPT
from app.dao import item_dao
from app.chains.schemas import ExtractedClues, ParseResult, Verdict, VerdictList
from app.infra import retrieval, websearch

log = logging.getLogger("market.guide")

# 候选够几条才算「够」。设计文档定的是 3
ENOUGH_COUNT = 3

# 语义检索的最低相似度。低于这个说明「沾不上边」，凑数没意义
MIN_SIM = 0.45

# 每轮取多少候选做判断
RECALL_TOP_K = 20

# relax 上限。图有环，没上限就是死循环
MAX_RELAX = 2

# 每条线索检索各取多少条，避免某条线把并集撑爆
CLUE_TOP_K = 10

# 整个 search 节点的总超时。到点用已拿到的出，不干等
SEARCH_TIMEOUT = 30.0

# 反查分批：Top10 → 11~20 → 21~30，总上限 30
SUPPLEMENT_BATCH = 10
SUPPLEMENT_MAX = 30

# 分档规则（设计文档 4.5）
SPLIT_PRICE_RATIO = 1.5   # 最高价 ÷ 最低价 > 1.5 才分档
SPLIT_MIN_COUNT = 4       # 少于 4 件不分档
SPLIT_TWO_TIER_MAX = 5    # 4~5 件分两档，6 件以上分三档


# ============================================================
# 类目名 → category_id 映射
# ============================================================
#
# ## 为什么需要这张表
#
# parse 节点让 LLM 把「我要买手机」解析成 category="手机"（给人看的字符串），
# 但检索要的是 category_id（MySQL/PG 里的数字）。中间得有个转换。
#
# ## 为什么写死而不去查表
#
# Python 服务有硬约束：**不连业务库 MySQL**。类目树在 MySQL 的 category 表里，
# 没法在运行时查。所以这里内置一份快照，跟后端 category 表的种子数据同步。
# 类目是运营层面的东西，一年也改不了几次，写死是可接受的代价。
# **改类目时记得同步这里**（搜 CATEGORY_IDS 就能找到）。
#
# ## 为什么要支持父类目展开
#
# 用户说「数码产品」时，手机、平板、笔记本、相机、耳机都该算。
# 所以父类目映射成整棵子树，不是它自己一个 id。
#
# ## 为什么这件事很重要（踩过的坑）
#
# 用户搜「3000-4000 能 120 帧玩三角洲的手机」，parse 明明给了 category=手机，
# 但检索压根没用它——只拿 keywords 做语义匹配。「120帧」「三角洲」这两个词
# 在游戏本描述里出现得最多，于是 4 台笔记本把手机全挤掉了。
# 用户当场问：我要买手机你推电脑？
# 类目是**硬约束**，不是参考项。

CATEGORY_IDS: dict[str, list[int]] = {
    # 顶层
    "数码": [2, 3, 4, 5, 6],
    "家居": [11, 12, 13],
    "服饰": [21, 22, 23],
    "图书": [31, 32, 33],
    "运动户外": [41, 42, 43],
    # 数码子类
    "手机": [2],
    "平板": [3],
    "笔记本": [4],
    "电脑": [4],          # 口语里「电脑」基本都指笔记本
    "相机": [5],
    "耳机音响": [6],
    "耳机": [6],
    "音响": [6],
    # 家居子类
    "家具": [11],
    "厨具": [12],
    "家用电器": [13],
    "家电": [13],
    # 服饰子类
    "服装": [21],
    "衣服": [21],
    "鞋靴": [22],
    "鞋": [22],
    "箱包": [23],
    # 图书子类
    "教材教辅": [31],
    "教材": [31],
    "小说文学": [32],
    "小说": [32],
    "漫画绘本": [33],
    "漫画": [33],
    # 运动户外子类
    "健身器材": [41],
    "健身": [41],
    "球类": [42],
    "骑行装备": [43],
    "骑行": [43],
}


def _resolve_category(category: str) -> list[int]:
    """把 parse 出来的类目名翻译成 category_id 列表。

    匹配策略：先精确命中，再做包含匹配（「数码相机」→ 相机）。
    都匹配不上返回空列表，表示不按类目过滤——
    宁可放宽也不要因为类目翻译失败把结果全过滤光。
    """
    name = (category or "").strip()
    if not name:
        return []

    if name in CATEGORY_IDS:
        return CATEGORY_IDS[name]

    # 后缀优先：中文类目名几乎总在词尾（「二手手机」「数码相机」「蓝牙耳机」）。
    # 先做后缀匹配能解决「数码」和「相机」同为 2 字时的歧义——
    # 「数码相机」以「相机」结尾，就该是相机，不是整个数码大类。
    for key in sorted(CATEGORY_IDS, key=len, reverse=True):
        if name.endswith(key):
            return CATEGORY_IDS[key]

    # 再退到包含匹配
    for key in sorted(CATEGORY_IDS, key=len, reverse=True):
        if key in name:
            return CATEGORY_IDS[key]
    return []


# ============================================================
# 数据结构
# ============================================================


@dataclass
class Candidate:
    """候选商品。

    只有 Python 侧能拿到的字段：item_id / 价格 / 状态 / 相似度。
    标题、封面、描述由 Java 回查后补上——所以这里刻意不放 title，
    避免哪天有人图省事直接在 Python 里读，破坏「不碰业务库」的约束。
    """

    item_id: int
    price: float | None = None
    status: str | None = None
    similarity: float = 0.0

    # 来源标记，用于排序和降级说明
    from_vector: bool = False     # 语义检索命中
    from_clue_model: bool = False  # 型号精确命中
    from_clue_brand: bool = False  # 品牌系列命中
    from_clue_feature: bool = False  # 特征语义命中

    hit_clues: list[str] = field(default_factory=list)

    # LLM 判断结果
    matched: bool = False
    insufficient: bool = False    # 描述没写，判断不了
    # 判断依据：explicit（描述明写）/ inferred（按型号配置推断）/ unknown
    basis: str = "unknown"
    reason: str = ""
    evidence: str = ""
    evidence_source: str = ""     # "描述" / "配置推断"

    @property
    def confirmed(self) -> bool:
        """参数是否已确认符合。"""
        return self.matched and not self.insufficient

    @property
    def priority(self) -> int:
        """排序优先级，数字越小越靠前（反向优先规则的落地）。

        1 = 平台在卖 + 确认符合（描述写了，或反向搜补上了参数）
        2 = 平台在卖 + 描述没写、无法判断
        （平台没有只有正向线索的，压根不会进候选池）
        """
        if self.confirmed:
            return 1
        return 2


class GuideState(TypedDict, total=False):
    """图的状态。

    _emit 是回调函数，不参与序列化——这里用 ainvoke 而非带 checkpoint 的持久化，
    所以塞函数进 state 没问题。
    """

    query: str
    parsed: dict[str, Any]
    # 用户原话里的预算。relax 会把 parsed 里的值一轮轮抬高，
    # 但跟用户复述条件时必须说原始的，不能替他改口。
    original_budget_max: float | None
    original_budget_min: float | None
    candidates: list[Candidate]
    # item_id → content（标题\n描述）。search 阶段取过一次，answer 阶段还要用
    texts: dict[int, str]
    # 第一轮联网提炼出的线索。relax 轮次直接复用，不再联网
    clues: dict[str, Any] | None
    enough: bool
    relax_count: int
    degraded: str            # "" / "L1"
    notice: str              # 给用户的提示（正向搜到但平台没货等）
    tiers: list[dict[str, Any]]
    answer_text: str
    # Java 已查好的商品详情（item_id → {title, price, coverUrl...}）。
    # Python 不碰 MySQL，所以详情一律由外部传进来。
    details: dict[int, dict[str, Any]]
    _emit: Callable[[dict[str, Any]], Awaitable[None]] | None


def _llm() -> ChatOpenAI:
    """建 LLM 客户端。

    temperature=0.2：找货要的是判断，不是创意。太高会把「不确定」说成「确定」。
    max_retries=0：重试交给图层的降级逻辑，不在这里默默重试拖时间。
    """
    return ChatOpenAI(
        model=LLM_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        temperature=0.2,
        timeout=LLM_TIMEOUT,
        max_retries=0,
    )


async def _emit(state: GuideState, payload: dict[str, Any]) -> None:
    """安全地往外发一条事件。回调没配或抛错都不该中断流程。"""
    fn = state.get("_emit")
    if not fn:
        return
    try:
        await fn(payload)
    except Exception as exc:  # noqa: BLE001 - 推事件失败不影响算结果
        log.warning("事件推送失败：%s err=%s", payload.get("stage"), exc)


# ============================================================
# 节点 1：parse
# ============================================================



async def node_parse(state: GuideState) -> GuideState:
    """把口语需求拆成条件 + 搜索词。"""
    query = state["query"]

    parsed = ParseResult()
    try:
        llm = _llm().with_structured_output(ParseResult)
        parsed = await llm.ainvoke(PARSE_PROMPT.format(query=query))
        if parsed is None:
            parsed = ParseResult()
    except Exception as exc:  # noqa: BLE001 - 解析失败也要能往下走
        log.warning("parse 失败，退回原始查询：err=%s", exc)
        parsed = ParseResult(keywords=[query], search_queries=[query])

    # 兜底：模型没给搜索词就直接用原话（虽然分词差，总比没有强）
    if not parsed.search_queries:
        parsed.search_queries = [query]
    if not parsed.keywords:
        parsed.keywords = [query]

    await _emit(state, {
        "stage": "parse",
        "data": {
            "category": parsed.category,
            "budget_max": parsed.budget_max,
            "budget_min": parsed.budget_min,
            "keywords": parsed.keywords,
            "must_have": parsed.must_have,
        },
    })

    return {
        "parsed": parsed.model_dump(),
        # 记下用户原话里的预算。relax 会一轮轮把 parsed["budget_max"] 往上抬，
        # 抬到 4320 之后 answer 再拿它去说「你的预算是 4320」就变成瞎说了。
        # 原始值单独存一份，answer 只认这个。
        "original_budget_max": parsed.budget_max,
        "original_budget_min": parsed.budget_min,
    }


# ============================================================
# 节点 2：search（内部四步）
# ============================================================



async def _judge(query: str, parsed: dict[str, Any], candidates: list[Candidate],
                 texts: dict[int, str]) -> list[Candidate]:
    """LLM 逐条判断候选是否符合。

    texts 是 item_id → content 的映射（来自 item_vec.content，含标题和描述）。
    """
    if not candidates:
        return candidates

    lines = []
    for c in candidates:
        body = (texts.get(c.item_id) or "").replace("\n", " ")[:400]
        lines.append(f"{c.item_id} | {body or '（无描述）'}")

    prompt = JUDGE_PROMPT.format(
        must_have="、".join(parsed.get("must_have") or []) or "（无硬条件）",
        keywords="、".join(parsed.get("keywords") or []),
        items="\n".join(lines),
    )

    by_id: dict[int, Verdict] = {}
    try:
        llm = _llm().with_structured_output(VerdictList)
        result = await llm.ainvoke(prompt)
        if result is not None:
            for v in result.verdicts:
                by_id[v.item_id] = v
    except Exception as exc:  # noqa: BLE001
        log.warning("判断失败，全部标成无法判断：err=%s", exc)

    for c in candidates:
        v = by_id.get(c.item_id)
        if v is None:
            c.insufficient = True
            c.reason = "判断失败或未返回结果"
            continue
        c.matched = v.matched
        c.insufficient = v.insufficient
        c.reason = v.reason
        c.evidence = v.evidence
        # basis 决定卡片上的标注措辞：「描述明写」和「按配置推断」
        # 对用户的含义完全不一样，不能混成一句「已确认符合」。
        c.basis = (v.basis or "unknown").strip().lower()
        c.evidence_source = "描述" if c.basis == "explicit" else (
            "配置推断" if c.basis == "inferred" else ""
        )

    return candidates


def _item_search(category_ids: list[int] | None = None):
    """找货专用的向量检索函数。

    关键在 require_price=False：找货不该因为「这件商品没记价格」就搜不到它。
    而参考价统计（Step 15）必须要求有价格，所以那边用的是默认 True。

    retrieval.recall 的签名是固定的 search(vector, k, min_sim)，
    这里用 partial 把额外参数钉死，就不必去改公共骨架。

    category_ids 由调用方传：用户说了类目就必须按类目过滤（见 CATEGORY_IDS 注释）。
    partial 是绑定时刻的值，所以每次调用都要重新 partial，不能缓存。
    """
    if category_ids:
        return functools.partial(item_dao.search_similar,
                                 require_price=False, category_ids=category_ids)
    return functools.partial(item_dao.search_similar, require_price=False)


async def _vector_recall(parsed: dict[str, Any]) -> list[Candidate]:
    """第 1 步：语义检索（本地，不联网）。

    用户说了类目就在这里硬过滤。类目是约束不是参考——
    「我要买手机」结果推笔记本，用户会直接认为这功能是坏的。
    """
    query = " ".join(
        (parsed.get("keywords") or []) + (parsed.get("must_have") or [])
    ).strip()
    if not query:
        query = parsed.get("search_queries", [""])[0] if parsed.get("search_queries") else ""

    cat_ids = _resolve_category(parsed.get("category") or "")

    rows = await retrieval.recall(
        query=query,
        search=_item_search(cat_ids),
        top_k=RECALL_TOP_K,
        min_sim=MIN_SIM,
        relative_ratio=0.6,
    )

    out: list[Candidate] = []
    for item_id, price, status, sim in rows:
        # 只保留在售的（Java 侧也会过滤，这里先挡一道省流量）
        if status and status != "ON_SALE":
            continue
        # 预算过滤：用户说了预算上限，超的直接扔
        bmax = parsed.get("budget_max")
        if bmax and price is not None and price > bmax:
            continue
        bmin = parsed.get("budget_min")
        if bmin and price is not None and price < bmin:
            continue
        # price 从 pgvector 的 numeric 列取出来是 Decimal。
        # 一律在这里转成 float：Candidate.price 声明的是 float，下游（排序、
        # 分档、拼文案、SSE 帧）全按 float 处理。Decimal 漏到 json.dumps 里
        # 会直接抛错，而且报错点在很远的地方，很难联想到是这里。
        out.append(Candidate(
            item_id=item_id,
            price=float(price) if price is not None else None,
            status=status,
            similarity=sim,
            from_vector=True,
        ))
    return out


async def _fetch_contents(item_ids: list[int]) -> dict[int, str]:
    """取候选的文本内容（标题+描述）。

    这是 Python 唯一能读到的商品文本，来自 item_vec.content，
    不是业务库——所以没破坏「Python 不碰 MySQL」的约束。
    """
    if not item_ids:
        return {}
    return await item_dao.get_contents(item_ids)



async def _extract_clues(query: str, material: str) -> ExtractedClues:
    """第 3 步：从正向搜索结果里提炼三线线索。"""
    if not material.strip():
        return ExtractedClues()
    try:
        llm = _llm().with_structured_output(ExtractedClues)
        out = await llm.ainvoke(EXTRACT_PROMPT.format(query=query, material=material))
        return out or ExtractedClues()
    except Exception as exc:  # noqa: BLE001
        log.warning("线索提炼失败：err=%s", exc)
        return ExtractedClues()


def _reverse_queries(candidates: list[Candidate], texts: dict[int, str],
                     parsed: dict[str, Any]) -> list[str]:
    """第 3 步的反向搜索：给描述没写参数、但标题里有型号的商品查规格。

    怎么判断「标题里有型号」：content 的第一行是标题，
    取前 40 字里有字母/数字混排的词，当作型号候选（如「MG-20」「GT-1000」）。
    """
    need = []
    for c in candidates:
        if c.confirmed:
            continue
        body = texts.get(c.item_id) or ""
        title = body.split("\n", 1)[0][:60]
        # 型号特征：包含数字且有字母，长度 3~30
        tokens = [t for t in title.replace("，", " ").replace(",", " ").split()
                  if 3 <= len(t) <= 30 and any(ch.isdigit() for ch in t)
                  and any(ch.isalpha() for ch in t)]
        if not tokens:
            continue
        model = tokens[0]
        # 用需求里的特征词拼出查询，比如「MG-20 卡农接口 规格」
        feature = next((k for k in parsed.get("keywords", []) if len(k) >= 2), "")
        q = f"{model} {feature} 规格".strip()
        need.append(q)
        if len(need) >= 3:
            break
    return need


async def _clue_recall(
    clues: ExtractedClues,
    candidate_map: dict[int, Candidate],
    texts: dict[int, str],
    query: str,
    parsed: dict[str, Any],
) -> None:
    """第 3 步的后半段：拿线索去平台里捞商品，**就地扩充 candidate_map**。

    三线并行地取并集：

        ① 特征语义   features 拼成一句话做向量检索（如「卡农接口 XLR 平衡输出」）
        ② 品牌系列   brands 在 item_vec.content 里模糊匹配
        ③ 具体型号   models 同上

    为什么三线都要：向量检索擅长「意思像」，但对具体型号名不敏感
    （搜「MG-20」可能召回一堆效果器）；文本匹配正好补这个缺口，
    但对同义说法无能为力。两者互补。

    为什么不返回新 dict 而是就地改：Candidate 身上带 from_clue_* 标记和
    hit_clues 命中词，这些要在去重合并时保留（同一件商品可能被三条线都命中，
    命中词越多说明越相关）。返回新对象会把已有标记冲掉。

    Args:
        clues: LLM 从联网资料里提炼的检索线索
        candidate_map: 当前候选池，函数会往里加新候选
        texts: item_id → 标题+描述，新候选的文本也会补进来
        query: 用户原话（兜底用）
        parsed: 解析后的条件（判断新候选时要用）
    """
    # ① 特征语义
    # 线索检索同样受类目约束：用户要手机，联网资料里蹦出「笔记本」相关品牌词时，
    # 不能顺着这个词把笔记本捞进来。
    cat_ids = _resolve_category(parsed.get("category") or "")
    bmax = parsed.get("budget_max")
    bmin = parsed.get("budget_min")

    def _in_budget(p: Any) -> bool:
        """线索检索的预算闸门。

        踩过的坑：语义检索那一层是有预算过滤的，但线索这一层忘了加。
        用户要「2000 左右的数码」，线索里蹦出个游戏本型号，
        4000 的蛟龙照样被捞进候选池，最后出现在推荐里。用户看着莫名其妙：
        我 2000 的预算你推 4000 的？
        """
        if p is None:
            return True
        try:
            v = float(p)
        except (TypeError, ValueError):
            return True
        if bmax and v > bmax:
            return False
        if bmin and v < bmin:
            return False
        return True

    feature_query = " ".join(clues.features[:5])
    if feature_query:
        try:
            frows = await retrieval.recall(
                query=feature_query, search=_item_search(cat_ids),
                top_k=CLUE_TOP_K, min_sim=MIN_SIM, relative_ratio=0.6,
            )
            for item_id, price, status, sim in frows:
                if status and status != "ON_SALE":
                    continue
                if not _in_budget(price):
                    continue
                if item_id not in candidate_map:
                    candidate_map[item_id] = Candidate(
                        item_id=item_id,
                        price=float(price) if price is not None else None,
                        status=status,
                        similarity=sim, from_clue_feature=True,
                    )
                else:
                    candidate_map[item_id].from_clue_feature = True
        except Exception as exc:  # noqa: BLE001
            log.warning("特征语义检索失败：err=%s", exc)

    # ② 品牌系列 + ③ 具体型号（都在 item_vec.content 里模糊匹配）
    try:
        brand_rows = await item_dao.search_by_text(
            clues.brands, top_k=CLUE_TOP_K, category_ids=cat_ids,
        ) if clues.brands else []
        model_rows = await item_dao.search_by_text(
            clues.models, top_k=CLUE_TOP_K, category_ids=cat_ids,
        ) if clues.models else []
    except Exception as exc:  # noqa: BLE001
        log.warning("线索文本检索失败：err=%s", exc)
        brand_rows, model_rows = [], []

    for rows, flag in ((brand_rows, "brand"), (model_rows, "model")):
        for item_id, price, status, hit_terms in rows:
            if status and status != "ON_SALE":
                continue
            if not _in_budget(price):
                continue
            if item_id not in candidate_map:
                candidate_map[item_id] = Candidate(
                    item_id=item_id, price=float(price) if price is not None else None, status=status,
                )
            c = candidate_map[item_id]
            if flag == "brand":
                c.from_clue_brand = True
            else:
                c.from_clue_model = True
            for t in hit_terms:
                if t not in c.hit_clues:
                    c.hit_clues.append(t)

    # 新进来的候选还没做过 LLM 判断，补一轮
    new_ones = [c for c in candidate_map.values() if not c.reason and c.item_id not in texts]
    if new_ones:
        new_texts = await _fetch_contents([c.item_id for c in new_ones])
        texts.update(new_texts)
        await _judge(query, parsed, new_ones, texts)


async def node_search(state: GuideState) -> GuideState:
    """凑候选池：语义检索 → 判断 → 不够才联网 → 反向优先排序。"""
    parsed = state["parsed"]
    query = state["query"]
    degraded = state.get("degraded", "")
    notice = state.get("notice", "")

    # ---------- 第 1 步：语义检索 ----------
    await _emit(state, {"stage": "search", "step": 1, "data": {"status": "语义检索中"}})

    try:
        vector_hits = await asyncio.wait_for(_vector_recall(parsed), timeout=10)
    except asyncio.TimeoutError:
        vector_hits = []
        degraded = "L1"
        log.warning("语义检索超时")

    candidate_map: dict[int, Candidate] = {c.item_id: c for c in vector_hits}
    await _emit(state, {
        "stage": "search", "step": 1,
        "data": {"count": len(candidate_map), "status": "语义检索完成"},
    })

    # ---------- 第 2 步：LLM 判断够不够 ----------
    await _emit(state, {"stage": "search", "step": 2, "data": {"status": "判断描述是否写明参数"}})

    texts = await _fetch_contents(list(candidate_map.keys()))
    judged = await _judge(query, parsed, list(candidate_map.values()), texts)

    confirmed = [c for c in judged if c.confirmed]
    await _emit(state, {
        "stage": "search", "step": 2,
        "data": {"matched": len(confirmed), "status": "判断完成"},
    })

    # 够 3 条 → 短路，不联网
    if len(confirmed) >= ENOUGH_COUNT:
        candidates = sorted(judged, key=lambda c: (c.priority, -c.similarity))
        await _emit(state, {
            "stage": "search", "step": 4,
            "data": {"count": len(candidates), "degraded": degraded, "short_circuit": True},
        })
        return {"candidates": candidates, "texts": texts, "enough": True,
                "degraded": degraded, "notice": notice}

    # ---------- 第 3 步：不够 3 条才联网，正反向并发 ----------
    # 已经降级过（上一轮联网失败）就不再试：relax 是「放宽条件再找一遍」，
    # 网络状态在这一轮里不会变好，重复打只会让用户多等两个 6 秒超时。
    if degraded == "L1" and state.get("relax_count", 0) > 0:
        await _emit(state, {
            "stage": "search", "step": 3,
            "data": {"forward": 0, "reverse": 0, "degraded": degraded,
                     "status": "上一轮联网已失败，跳过重试"},
        })
        candidates = sorted(candidate_map.values(), key=lambda c: (c.priority, -c.similarity))
        return {
            "candidates": candidates, "texts": texts,
            "enough": len([c for c in candidates if c.confirmed]) >= ENOUGH_COUNT,
            "degraded": degraded, "notice": notice,
        }

    # 线索复用：relax 只是放宽预算 / 去掉硬条件，**搜索词没变**，
    # 再联网一次拿到的还是同样几篇文章。所以第一轮拿到的线索直接存在 state 里，
    # 后续轮次复用，省掉 2~5 秒和一次被限流的风险。
    cached = state.get("clues")
    reused = cached is not None
    if reused:
        clues = ExtractedClues(**cached)
        net_ok = True
        forward_ok: list = []
        reverse_ok: list = []
        # 这一帧不在这里发：下面统一发第 3 步的「完成」帧，
        # 用 status 区分「复用」和「联网」，前端只显示一条，不会刷出两行
    else:
        await _emit(state, {"stage": "search", "step": 3, "data": {"status": "联网补充资料"}})

        forward_queries = parsed.get("search_queries") or [query]
        reverse_queries = _reverse_queries(list(candidate_map.values()), texts, parsed)

        async def run_forward():
            return await websearch.search_many(forward_queries, limit_each=3)

        async def run_reverse():
            return await websearch.search_many(reverse_queries, limit_each=2) if reverse_queries else []

        try:
            forward_res, reverse_res = await asyncio.wait_for(
                asyncio.gather(run_forward(), run_reverse(), return_exceptions=False),
                timeout=SEARCH_TIMEOUT,
            )
        except asyncio.TimeoutError:
            log.warning("联网搜索超时，走 L1 降级")
            degraded = "L1"
            forward_res, reverse_res = [], []
        except Exception as exc:  # noqa: BLE001
            log.warning("联网搜索失败，走 L1 降级：err=%s", exc)
            degraded = "L1"
            forward_res, reverse_res = [], []

        forward_ok = [r for r in forward_res if getattr(r, "ok", False)]
        reverse_ok = [r for r in reverse_res if getattr(r, "ok", False)]
        net_ok = bool(forward_ok or reverse_ok)

        if not net_ok and not degraded:
            # 联网全挂且语义检索也没凑够 → 记 L1
            degraded = "L1"

        clues = ExtractedClues()
        if net_ok:
            material = websearch.build_summary(forward_ok, max_chars=1000)
            clues = await _extract_clues(query, material)

    # ---------- 三线检索（取并集） ----------
    if net_ok:
        await _clue_recall(clues, candidate_map, texts, query, parsed)

    await _emit(state, {
        "stage": "search", "step": 3,
        "data": {
            "forward": len(forward_ok), "reverse": len(reverse_ok),
            "degraded": degraded,
            "status": (
                "复用上一轮线索" if reused
                else ("联网完成" if net_ok else "联网不可用，已降级")
            ),
        },
    })

    # ---------- 第 4 步：反向优先排序 ----------
    candidates = list(candidate_map.values())
    # 排序键：优先级（确认符合的在前）→ 相似度 → 价格低到高
    candidates.sort(key=lambda c: (c.priority, -c.similarity, c.price or 0))

    confirmed = [c for c in candidates if c.confirmed]

    notice = ""
    if forward_ok and len(confirmed) < ENOUGH_COUNT:
        # 正向搜到了东西，但平台上没有足够的在售商品 —— 转成提示而不是商品卡片
        models_hint = "、".join((parsed.get("keywords") or [])[:2])
        notice = (
            f"你说的这类需求，市面上有相关资料，但平台上暂时没有足够的在售商品"
            f"{'（参考：' + models_hint + '）' if models_hint else ''}。"
        )

    await _emit(state, {
        "stage": "search", "step": 4,
        "data": {"count": len(candidates), "confirmed": len(confirmed), "degraded": degraded},
    })

    return {
        "candidates": candidates,
        "texts": texts,
        "clues": clues.model_dump() if net_ok else None,
        "enough": len(confirmed) >= ENOUGH_COUNT,
        "degraded": degraded,
        "notice": notice,
    }


# ============================================================
# 节点 3：decide
# ============================================================


async def node_decide(state: GuideState) -> GuideState:
    """判断够不够。是否走 relax 由下面的条件边函数决定。"""
    candidates = state.get("candidates") or []
    enough = state.get("enough", False)

    if enough:
        return {"enough": True}

    # 相关性兜底：候选里最高相似度都低得离谱，说明找到的都沾不上边
    top_sim = max((c.similarity for c in candidates), default=0.0)
    if top_sim < MIN_SIM * 0.8 and candidates:
        state["enough"] = False

    return {"enough": state.get("enough", False)}


def route_after_decide(state: GuideState) -> str:
    """条件边：够 → answer；不够且还有放宽次数 → relax；否则 answer（没找到分支）。"""
    if state.get("enough"):
        return "answer"
    if state.get("relax_count", 0) < MAX_RELAX:
        return "relax"
    return "answer"


# ============================================================
# 节点 4：relax
# ============================================================


async def node_relax(state: GuideState) -> GuideState:
    """放宽条件，然后回到 search 再来一轮。

    两轮，逐轮放宽：
        第 1 轮：预算 × 1.2
        第 2 轮：预算 × 1.2 + 去掉 must_have

    为什么必须有上限：图有环。放宽太多次用户会翻脸
    （「我说 5000 你给我推 8000 的？」）。
    """
    parsed = dict(state.get("parsed") or {})
    round_no = state.get("relax_count", 0) + 1

    if parsed.get("budget_max"):
        parsed["budget_max"] = round(parsed["budget_max"] * 1.2, 2)
    if parsed.get("budget_min"):
        # 下限往下放，别越放越高
        parsed["budget_min"] = round(parsed["budget_min"] * 0.8, 2)
    if round_no >= 2:
        parsed["must_have"] = []

    await _emit(state, {
        "stage": "relax",
        "data": {
            "round": round_no,
            "budget_max": parsed.get("budget_max"),
            "dropped_must_have": round_no >= 2,
        },
    })

    return {"parsed": parsed, "relax_count": round_no, "enough": False}


# ============================================================
# 节点 5：answer
# ============================================================



def _title_of(item_id: int, texts: dict[int, str], details: dict[int, dict[str, Any]] | None = None) -> str:
    """取商品标题。

    优先用外部传进来的 details（Java 查的真标题），
    没有就退回 item_vec.content 的第一行——建索引时第一行就是标题。
    两条路都不通才用「商品#id」，保证 LLM 至少有个可念的名字。
    """
    if details:
        t = (details.get(item_id) or {}).get("title")
        if t:
            return str(t)
    body = texts.get(item_id) or ""
    first = body.split("\n", 1)[0].strip()
    return first[:60] if first else f"商品#{item_id}"


def _build_result_block(
    candidates: list[Candidate],
    texts: dict[int, str],
    details: dict[int, dict[str, Any]] | None = None,
) -> str:
    """把候选拼成给 LLM 的文本。"""
    if not candidates:
        return "（没有找到候选商品）"

    lines = []
    for i, c in enumerate(candidates, 1):
        title = _title_of(c.item_id, texts, details)
        price = c.price
        if price is None and details:
            price = (details.get(c.item_id) or {}).get("price")

        # 注意：pgvector 表里的 price 是 numeric，psycopg 返回的是 Decimal，
        # 不是 int/float。以前写 isinstance(price, (int, float)) 判成 False，
        # 结果每件商品都被说成「价格待确认」——用户看着明明有价。
        # 统一转 float 判断，转不动才算缺。
        price_txt = "价格待确认"
        if price is not None:
            try:
                p = float(price)
                if p > 0:
                    price_txt = f"{p:.0f} 元"
            except (TypeError, ValueError):
                pass

        if c.confirmed:
            detail = c.reason or c.evidence
            if c.basis == "inferred":
                tag = f"按配置推断可以：{detail}" if detail else "按配置推断可以"
            else:
                tag = f"描述里写明了：{detail}" if detail else "描述里写明了符合"
        elif c.insufficient:
            tag = "⚠️ 描述没提相关参数"
        else:
            tag = f"不太符合：{c.reason}" if c.reason else "不匹配"

        lines.append(f"{i}. {title} | {price_txt} | {tag}")
    return "\n".join(lines)


def _split_tiers(candidates: list[Candidate]) -> list[dict[str, Any]]:
    """按价位分档（设计文档 4.5 的②）。

    规则：
        - 少于 4 件 → 不分档
        - 最高价 ÷ 最低价 ≤ 1.5 → 不分档
        - 4~5 件 → 两档
        - 6 件以上 → 三档

    为什么不是「直接给最好的 3 个」：用户没说预算时，
    「哪个最合适」根本说不清——便宜的和贵的满足的是不同需求。
    分档是给「差异」，不是给「排名」。

    为什么用价格区间当档名，而不是「入门/中端/高端」：
    入门/中端/高端是**主观评价**，谁算入门谁算高端没有客观标准，
    而且容易让买到「入门档」的人觉得被看低了。直接标区间是客观事实，
    用户自己就能对上自己的预算。
    """
    priced = [c for c in candidates if c.price and c.price > 0]
    if len(priced) < SPLIT_MIN_COUNT:
        return []

    prices = [c.price for c in priced]
    low, high = min(prices), max(prices)
    if low <= 0 or high / low <= SPLIT_PRICE_RATIO:
        return []

    n = len(priced)
    tier_count = 2 if n <= SPLIT_TWO_TIER_MAX else 3
    ordered = sorted(priced, key=lambda c: c.price)

    size = math.ceil(n / tier_count)

    tiers = []
    for i in range(tier_count):
        chunk = ordered[i * size:(i + 1) * size]
        if not chunk:
            continue
        # 必须转 float：price 从 pgvector 的 numeric 取出来是 Decimal，
        # 直接塞进 SSE 帧会让 json.dumps 抛「Object of type Decimal is not
        # JSON serializable」，结果是文案正常出、但它后面那帧 result 挂掉，
        # 前端只看到「0 件商品」——排查起来极具迷惑性。
        lo, hi = float(chunk[0].price), float(chunk[-1].price)
        label = f"{lo:.0f} 元" if lo == hi else f"{lo:.0f}–{hi:.0f} 元"
        tiers.append({
            "label": label,
            "min_price": lo,
            "max_price": hi,
            "count": len(chunk),
            "item_ids": [c.item_id for c in chunk],
        })
    return tiers


def _conditions_for_answer(state: GuideState) -> dict[str, Any]:
    """给 answer 用的条件快照。

    parsed 在 relax 环节会被一轮轮改宽（预算 ×1.2 两次 + 第 2 轮丢掉 must_have）。
    但文案里跟用户复述「你要求的是 XXX」时，必须说**他原话里的条件**，
    说放宽后的值等于在替他改口。
    """
    parsed = dict(state.get("parsed") or {})
    original = {
        "budget_max": state.get("original_budget_max"),
        "budget_min": state.get("original_budget_min"),
    }
    if original["budget_max"] is not None:
        parsed["budget_max"] = original["budget_max"]
    if original["budget_min"] is not None:
        parsed["budget_min"] = original["budget_min"]

    # 顺便告诉模型这次放宽过，免得它拿放宽后的候选说「都在你预算内」
    if state.get("relax_count", 0) > 0:
        parsed["_relaxed"] = True
        parsed["_relaxed_budget_max"] = (state.get("parsed") or {}).get("budget_max")
    return parsed


async def node_answer(state: GuideState) -> GuideState:
    """生成推荐文案（流式）。"""
    query = state["query"]
    parsed = state.get("parsed") or {}
    candidates = state.get("candidates") or []
    details = state.get("details") or {}
    # 候选的文本（标题\n描述）还在 search 阶段的临时表里，
    # 这里按需再取一次：answer 要用标题，而 Candidate 本身刻意不存标题
    texts = state.get("texts") or {}

    confirmed = [c for c in candidates if c.confirmed]
    uncertain = [c for c in candidates if c.insufficient]

    # 有确认的就只推确认的；一件都没有就把「无法判断」的也列出来但要说清楚
    show = confirmed if confirmed else uncertain
    show = show[:8]

    # 缺标题的补一次
    missing = [c.item_id for c in show if c.item_id not in texts]
    if missing:
        try:
            texts.update(await _fetch_contents(missing))
        except Exception as exc:  # noqa: BLE001
            log.warning("answer 阶段取商品文本失败：err=%s", exc)

    tiers = _split_tiers(show)
    result_block = _build_result_block(show, texts, details)

    # 分层：有分档就按档说，没分档就平铺
    if tiers:
        tier_lines = ["按价位分了档："]
        for t in tiers:
            ids = t["item_ids"]
            names = "、".join(_title_of(i, texts, details) for i in ids)
            tier_lines.append(f"{t['label']}（{t['count']} 件）：{names}")
        result_block = "\n".join(tier_lines) + "\n\n明细：\n" + result_block

    if state.get("notice"):
        result_block = f"【平台提示】{state['notice']}\n\n" + result_block

    if state.get("degraded") == "L1":
        # 别再写「联网不可用」了：用户不知道也不关心你联没联网，
        # 他只关心「判断靠不靠得住」。说清楚依据是什么就够了。
        result_block += (
            "\n\n【说明】这次没查到额外的参考资料，判断依据是商品型号和配置本身。"
            "按配置推断的会标出来，描述没写的会提示去问卖家。"
        )

    nothing_hint = ""
    if not confirmed:
        uncertain = [c for c in show if c.insufficient]
        if uncertain:
            nothing_hint = (
                f"没有百分之百确认符合的，但有 {len(uncertain)} 件描述没写全相关参数。"
                "**不要说「没找到」**——要说「找到这几件对得上的，只是卖家描述里没写清 XXX」，"
                "把每件缺什么信息点出来，让用户去问卖家。这类仍然是有效线索，不是失败。"
            )
        else:
            nothing_hint = (
                "这次确实没筛出对得上的商品。**开头不要写「没找到」「抱歉」「无法」**，"
                "用「这次没筛出对得上的」这种平铺说法，然后立刻给 2~3 条可操作的建议"
                "（换关键词、放宽预算、关注上新）。语气是「帮你把范围看了」，不是「我办不到」。"
            )

    prompt = ANSWER_PROMPT.format(
        query=query,
        # 这里必须用「用户原话里的预算」，不能用 relax 之后被抬高过的值。
        # 踩过一次：relax 两轮把 3000 抬到 4320，answer 照着实参念，
        # 用户看到「解析出的预算上限是 4320，跟你说的 3000 对不上」——一脸问号。
        conditions=json.dumps(_conditions_for_answer(state), ensure_ascii=False),
        result_block=result_block,
        nothing_hint=nothing_hint,
    )

    # 流式生成，边生成边往外推
    chunks: list[str] = []
    try:
        llm = _llm()
        async for chunk in llm.astream(prompt):
            delta = getattr(chunk, "content", "") or ""
            if delta:
                chunks.append(delta)
                await _emit(state, {"stage": "answer", "delta": delta})
    except Exception as exc:  # noqa: BLE001
        log.warning("生成推荐失败：err=%s", exc)
        fallback = "抱歉，推荐文案生成失败。"
        chunks = [fallback]
        await _emit(state, {"stage": "answer", "delta": fallback})

    return {"answer_text": "".join(chunks), "tiers": tiers}


# ============================================================
# 图组装
# ============================================================

_graph = None


def build_graph():
    """组装并编译图。模块级缓存，避免每个请求都重建。"""
    global _graph
    if _graph is not None:
        return _graph

    g = StateGraph(GuideState)

    g.add_node("parse", node_parse)
    g.add_node("search", node_search)
    g.add_node("decide", node_decide)
    g.add_node("relax", node_relax)
    g.add_node("answer", node_answer)

    g.set_entry_point("parse")
    g.add_edge("parse", "search")
    g.add_edge("search", "decide")

    # 条件边：decide 之后分三条路
    g.add_conditional_edges(
        "decide",
        route_after_decide,
        {"answer": "answer", "relax": "relax"},
    )

    # 放宽后回到 search，形成环
    g.add_edge("relax", "search")
    g.add_edge("answer", END)

    _graph = g.compile()
    return _graph


async def run_guide(
    query: str,
    emit: Callable[[dict[str, Any]], Awaitable[None]],
    details: dict[int, dict[str, Any]] | None = None,
) -> GuideState:
    """对外入口：跑一遍图。

    details 是 Java 已经查好的商品详情（item_id → {title, price, ...}）。
    为什么从外面传：Python 不碰 MySQL，商品详情一律由 Java 提供。
    第一批（语义检索命中的）由 Java 先查；三线检索新捞到的，
    由路由层在拿到结果后二次回查再补进来。
    """
    graph = build_graph()
    init: GuideState = {
        "query": query,
        "parsed": {},
        "original_budget_max": None,
        "original_budget_min": None,
        "candidates": [],
        "texts": {},
        "clues": None,
        "enough": False,
        "relax_count": 0,
        "degraded": "",
        "notice": "",
        "tiers": [],
        "answer_text": "",
        "details": details or {},
        "_emit": emit,
    }
    result = await graph.ainvoke(init)
    return result  # type: ignore[return-value]
