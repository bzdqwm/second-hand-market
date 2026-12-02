"""黑名单精确匹配（Step 13 第 5 项）。

分工：
    core/normalize.py     全角 / 零宽 / 分隔伪装 → 拉平成可比文本（带原文位置映射）
    services/blacklist.py 这个文件：词表加载 → 变体生成 → AC 自动机多模式匹配

为什么要有这一层（而不是只靠规则检索）：
    向量检索对「具体名词」不敏感 —— 用户写一个具体品名，向量可能召回「管制刀具」，
    也可能召回「濒危野生动植物制品」，靠相似度赌。黑名单是精确命中：词在表里就拦，
    不赌。所以它排在 Step 14 四层链路的第一层，命中即拦，不走 LLM。

变形覆盖（都在这一步解决，不写具体词）：
    词表词 → 归一化形式（全角/大小写/分隔符差异自动抹平）
           → 拼音全拼（同音字、直接打拼音）
           → 拼音首字母（只对 3 字以上的词生成，否则太容易误报）

为什么拼音只给「中置信」：
    "yaopin" 这种串和正常英文单词撞的概率不低，所以拼音命中单独标出来，
    第 4 层（Step 14）可以据此降权或转人工，而不是当成铁证。

接口只回 rule_id / title，**不回命中的具体词** —— 命中词本身就是敏感内容，
吐给前端和日志没有好处，审核台显示「因 VI004 · 管制刀具 被拦」就够了。
"""

import json
import logging
import os
import threading
import time
from collections import deque

from pypinyin import lazy_pinyin

from app.core.config import DATA_DIR
from app.core.normalize import looks_fragmented, normalize

log = logging.getLogger("market.blacklist")

BLACKLIST_FILE = os.path.join(DATA_DIR, "blacklist.jsonl")

# 变体长度门槛：太短的拼音串（"yp" 之类）通篇误报，得不偿失
PINYIN_MIN_LEN = 4
PINYIN_INITIAL_MIN_LEN = 3

CONFIDENCE = {"term": "high", "pinyin": "medium", "pinyin_initial": "low"}

# 两字词容易撞上正常商品名（「机械」之于「机械键盘」），命中归中置信；
# 三字以上基本是具体品名，直接高置信。拼音一律不上 high：它天然会撞英文串。
SHORT_TERM_LEN = 2


class _Node:
    __slots__ = ("next", "fail", "out")

    def __init__(self) -> None:
        self.next: dict[str, "_Node"] = {}
        self.fail: "_Node | None" = None
        self.out: list[tuple] = []      # [(rule_id, 模式长度, via)]


# 缓存：mtime -> 自动机 / 模式数 / 规则元数据
_cache: dict = {"mtime": None, "root": None, "patterns": 0, "rules": 0, "meta": {}}
_lock = threading.Lock()


def _py_variants(term: str) -> list[tuple[str, str]]:
    """词的拼音变体：[(串, via)]。含非汉字的词跳过。"""
    if not all("\u4e00" <= c <= "\u9fff" for c in term):
        return []
    try:
        syllables = [s for s in lazy_pinyin(term) if s]
    except Exception:                    # noqa: BLE001 - 词奇怪就跳过，别让整表加载失败
        return []
    if not syllables:
        return []

    out = []
    full = "".join(syllables)
    if len(full) >= PINYIN_MIN_LEN:
        out.append((full, "pinyin"))
    initials = "".join(s[0] for s in syllables)
    if len(initials) >= PINYIN_INITIAL_MIN_LEN:
        out.append((initials, "pinyin_initial"))
    return out


def _build(rows: list[dict]) -> tuple[_Node, int]:
    """词表 → AC 自动机。返回 (root, 模式总数)。"""
    patterns: dict[str, list[tuple]] = {}
    for row in rows:
        rid = row["rule_id"]
        for term in row.get("terms") or []:
            norm = normalize(term)[0]
            if len(norm) < 2:
                continue
            patterns.setdefault(norm, []).append((rid, len(norm), "term"))
            for variant, via in _py_variants(term):
                patterns.setdefault(variant, []).append((rid, len(variant), via))

    root = _Node()
    for pat, metas in patterns.items():
        node = root
        for ch in pat:
            nxt = node.next.get(ch)
            if nxt is None:
                nxt = _Node()
                node.next[ch] = nxt
            node = nxt
        node.out.extend(metas)

    # BFS 建失败指针（AC 自动机的标准做法）
    q: deque[_Node] = deque()
    for child in root.next.values():
        child.fail = root
        q.append(child)
    while q:
        cur = q.popleft()
        for ch, nxt in cur.next.items():
            f = cur.fail
            while f is not root and ch not in f.next:
                f = f.fail
            nxt.fail = f.next[ch] if (ch in f.next and f.next[ch] is not nxt) else root
            nxt.out = nxt.out + nxt.fail.out       # 失败链上的模式也要算命中
            q.append(nxt)

    return root, len(patterns)


def _ensure_loaded() -> tuple[_Node, int]:
    """按 mtime 懒加载：改完词表不用重启服务。"""
    try:
        mtime = os.path.getmtime(BLACKLIST_FILE)
    except OSError:
        mtime = 0

    with _lock:
        if _cache["mtime"] == mtime and _cache["root"] is not None:
            return _cache["root"], _cache["patterns"]

        rows: list[dict] = []
        if mtime:
            with open(BLACKLIST_FILE, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        rows.append(json.loads(line))

        root, n = _build(rows)
        _cache.update({
            "mtime": mtime,
            "root": root,
            "patterns": n,
            "rules": len(rows),
            "meta": {r["rule_id"]: {"title": r.get("title", ""),
                                    "level": r.get("level", ""),
                                    "category": r.get("category", "")}
                     for r in rows},
        })
        log.info("黑名单已加载：%s 条规则，%s 个匹配模式", len(rows), n)
        return root, n


def reload() -> int:
    """强制重载（改完词表、测试时用）。返回模式数。"""
    with _lock:
        _cache["mtime"] = None
    _, n = _ensure_loaded()
    return n


def stats() -> dict:
    """词表规模，排查/健康检查用。"""
    _ensure_loaded()
    with _lock:
        return {"rules": _cache["rules"], "patterns": _cache["patterns"]}


def check(text: str) -> dict:
    """文本 → 黑名单命中。

    返回 {"hit", "matches": [...], "took_ms", "patterns"}
    matches 里**不含命中词本身**，只有 rule_id 和原文位置（前端高亮用）。
    """
    started = time.perf_counter()
    root, n_patterns = _ensure_loaded()

    norm, pos = normalize(text)
    hits: dict[str, dict] = {}

    if norm:
        node = root
        for i, ch in enumerate(norm):
            while node is not root and ch not in node.next:
                node = node.fail
            node = node.next.get(ch, root)
            for rid, plen, via in node.out:
                start = i - plen + 1
                if start < 0:
                    continue
                # 跨句拼接出来的假命中：原文跨度远超命中长度
                if looks_fragmented(pos, start, i + 1):
                    continue
                item = hits.setdefault(rid, {"spans": [], "vias": set(), "max_plen": 0})
                item["spans"].append([pos[start], pos[i] + 1])
                item["vias"].add(via)
                if via == "term":
                    item["max_plen"] = max(item["max_plen"], plen)

    with _lock:
        meta = _cache["meta"]

    matches = []
    for rid, item in hits.items():
        info = meta.get(rid, {})
        vias = sorted(item["vias"], key=lambda v: CONFIDENCE.get(v, "low"))
        best = vias[0]
        confidence = CONFIDENCE.get(best, "low")
        if best == "term" and 0 < item["max_plen"] <= SHORT_TERM_LEN:
            confidence = "medium"
        matches.append({
            "rule_id": rid,
            "title": info.get("title", ""),
            "level": info.get("level", ""),
            "category": info.get("category", ""),
            "via": best,
            "confidence": confidence,
            "hits": len(item["spans"]),
            "spans": sorted(item["spans"])[:8],   # 只回前 8 处，够展示
        })

    # 高置信在前；同置信度时命中次数多的在前
    order = {"high": 0, "medium": 1, "low": 2}
    matches.sort(key=lambda m: (order[m["confidence"]], -m["hits"]))

    return {
        "hit": bool(matches),
        "matches": matches,
        "took_ms": int((time.perf_counter() - started) * 1000),
        "patterns": n_patterns,
    }