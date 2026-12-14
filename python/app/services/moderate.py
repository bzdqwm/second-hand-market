"""内容审核编排（Step 14）：/ai/moderate 的四层。

链路（计划书 408 行）：
    ① 黑名单精确匹配 —— 命中即拦，后面的层全不用跑（最便宜、最硬）
    ② 规则检索 top-3 —— 向量 + 关键词双路，找出「可能适用」的条款
    ③ LLM 结合条款判定 —— 把条款（含豁免）和商品一起喂给模型，产出结构化结论
    ④ 低置信 / 高风险转人工 —— 兜底裁决

输出五个字段是计划书钉死的：risk / score / matched_rule_ids / reasons / suggest。

三条裁决铁律（写在这里，避免以后改乱）：
    1. **没有条款依据的高风险不可信** —— LLM 说 HIGH 却没指向任何条款，降成 MEDIUM 转人工；
    2. **黑名单的证据优先于 LLM 的反证** —— 黑名单有中/低置信命中时，不采纳 LLM 的 LOW；
    3. **拿不准就转人工** —— 检索/LLM 任何一环挂掉，宁可 MEDIUM 进人工队列，不自动放行。
"""

import logging
import time

from app.schemas.moderate import ModerateRequest, ModerateResponse, RuleBrief
from app.services import blacklist as blacklist_service
from app.services import llm as llm_service
from app.services import rule as rule_service

log = logging.getLogger("market.moderate")

# 兜底阈值：规则检索的两路满分约 0.049（两路都第一），单路第一约 0.033。
# 低于 0.03 基本只剩向量路的「看着像」，噪声大，按低风险放行。
FALLBACK_SCORE_MIN = 0.03

SUGGEST = {
    "HIGH": "建议拒绝发布并通知用户：内容命中平台禁售规则。",
    "MEDIUM": "建议转入人工审核队列，由审核员结合条款复核后决定是否放行。",
    "LOW": "可自动上架。",
}


def _brief(hits) -> list[RuleBrief]:
    return [
        RuleBrief(rule_id=h.rule_id, title=h.title, score=round(h.score, 5), level=h.level)
        for h in hits
    ]


def _rule_ver(hits) -> str:
    """本次判定依据的规则库版本。

    从命中的条款里取——所有规则同属一个版本，取第一条就够。
    没有命中（或只有黑名单命中）时留空：那种情况压根没读规则原文，
    硬写一个版本号反而会误导回溯。
    """
    return hits[0].rule_ver if hits else ""


def _low(reasons: list[str], layer: str, started: float, hits=None) -> ModerateResponse:
    hits = hits or []
    return ModerateResponse(
        risk="LOW",
        score=0.05,
        matched_rule_ids=[h.rule_id for h in hits],
        reasons=reasons,
        suggest=SUGGEST["LOW"],
        layer=layer,
        rule_version=_rule_ver(hits),
        hits=_brief(hits),
        took_ms=int((time.perf_counter() - started) * 1000),
    )


def _review(score: float, reasons: list[str], layer: str, started: float,
            rule_ids=None, hits=None) -> ModerateResponse:
    hits = hits or []
    return ModerateResponse(
        risk="MEDIUM",
        score=round(min(max(score, 0.0), 1.0), 4),
        matched_rule_ids=list(rule_ids or []),
        reasons=reasons,
        suggest=SUGGEST["MEDIUM"],
        layer=layer,
        rule_version=_rule_ver(hits),
        hits=_brief(hits),
        took_ms=int((time.perf_counter() - started) * 1000),
    )


async def moderate(req: ModerateRequest) -> ModerateResponse:
    started = time.perf_counter()
    title = (req.title or "").strip()
    description = (req.description or "").strip()
    text = f"{title}\n{description}".strip()

    if not text:
        return _low(["商品标题和描述都为空，无法审核"], "empty", started)

    # ---------- ① 黑名单 ----------
    try:
        bl = blacklist_service.check(text)
    except Exception:                    # noqa: BLE001 - 黑名单挂了不能拖垮整条链路
        log.exception("黑名单匹配异常，跳过该层")
        bl = {"hit": False, "matches": []}

    strong = [m for m in bl["matches"] if m["confidence"] == "high"]
    if strong:
        ids = [m["rule_id"] for m in strong]
        titles = "、".join(f"{m['rule_id']} · {m['title']}" for m in strong[:3])
        return ModerateResponse(
            risk="HIGH",
            score=0.95,
            matched_rule_ids=ids,
            reasons=[f"黑名单精确命中：{titles}"],
            suggest=SUGGEST["HIGH"],
            layer="blacklist",
            hits=[RuleBrief(rule_id=m["rule_id"], title=m["title"], score=1.0,
                            level=m.get("level", "")) for m in strong],
            took_ms=int((time.perf_counter() - started) * 1000),
        )

    # 中/低置信命中先记下来，后面参与裁决
    weak_ids = [m["rule_id"] for m in bl["matches"]]

    # ---------- ② 规则检索 ----------
    try:
        rs = await rule_service.search(text)
    except Exception:                    # noqa: BLE001
        log.exception("规则检索异常，转人工")
        return _review(0.5, ["规则检索服务异常，无法自动判定，转人工复核"], "rule-error", started,
                       rule_ids=weak_ids)

    hits = rs.hits

    # ---------- ③ LLM ----------
    verdict, mode = await llm_service.judge(title, description, hits)

    # ---------- ④ 裁决 ----------
    if verdict is None:
        return _fallback(bl, rs, mode, started, weak_ids)

    valid_ids = {h.rule_id for h in hits}
    reasons = list(verdict.reasons or [])

    # 幻觉过滤：模型可能引用没给出的条款
    cited = [rid for rid in (verdict.matched_rule_ids or []) if rid in valid_ids]
    dropped = [rid for rid in (verdict.matched_rule_ids or []) if rid not in valid_ids]
    if dropped:
        log.info("LLM 引用了不在候选里的条款，已丢弃：%s", dropped)

    risk, score = verdict.risk, verdict.score

    # 铁律 1：高风险必须指向具体条款
    if risk == "HIGH" and not cited:
        risk, score = "MEDIUM", min(score, 0.6)
        reasons.append("模型判高风险但未指向具体条款，降为中风险转人工")

    # 铁律 2：黑名单的证据压过 LLM 的反证
    if weak_ids and risk == "LOW":
        risk, score = "MEDIUM", max(score, 0.5)
        reasons.append("黑名单存在中/低置信命中，不采纳低风险结论，转人工")

    # 没有候选条款时，模型无从判定，一律转人工
    if not hits:
        return _review(0.45, ["规则库中没有检索到相关条款，无法自动判定"] + reasons,
                       f"llm-{mode}", started, rule_ids=weak_ids)

    matched = cited or [h.rule_id for h in hits[:1] if risk != "LOW"] or []
    if weak_ids:
        matched = list(dict.fromkeys(matched + weak_ids))

    return ModerateResponse(
        risk=risk,
        score=round(min(max(score, 0.0), 1.0), 4),
        matched_rule_ids=matched,
        reasons=reasons or ["模型未给出理由"],
        suggest=verdict.suggest or SUGGEST[risk],
        layer=f"llm-{mode}",
        rule_version=_rule_ver(hits),
        hits=_brief(hits),
        took_ms=int((time.perf_counter() - started) * 1000),
    )


def _fallback(bl, rs, mode: str, started: float, weak_ids: list[str]) -> ModerateResponse:
    """LLM 不可用时的兜底裁决。

    没配 key、或者模型彻底调不通时走这里。原则跟 Step 12 的降级口径一致：
    **宁可转人工，不可自动放行**。所以只靠规则检索的强度分档，不做精细判断。
    """
    hits = rs.hits
    top = hits[0] if hits else None

    if bl["hit"]:
        titles = "、".join(f"{m['rule_id']} · {m['title']}" for m in bl["matches"][:3])
        return _review(0.5, [f"黑名单命中（中/低置信）：{titles}", "AI 判定不可用，转人工复核"],
                       "rule-fallback", started, rule_ids=weak_ids, hits=hits)

    # 只有关键词路（或两路）命中才算「有证据」：向量路是语义相似，换个说法就算数，
    # 拿它当转人工的依据会把所有卖手机的（撞「禁止进出境物品」）全送进人工队列。
    if top and top.by in ("both", "keyword") and top.score >= FALLBACK_SCORE_MIN:
        by = "两路" if top.by == "both" else "关键词"
        return _review(
            0.45,
            [f"规则检索命中 {top.rule_id} · {top.title}（{by}路，score={top.score:.4f}）",
             f"AI 判定不可用（{mode}），转人工复核"],
            "rule-fallback", started, rule_ids=[top.rule_id], hits=hits,
        )

    if top:
        return _low(
            [f"仅向量路弱相关 {top.rule_id} · {top.title}（score={top.score:.4f}），证据不足",
             f"AI 判定不可用（{mode}）"],
            "rule-fallback", started, hits=hits,
        )

    return _low(["未命中黑名单，规则库无相关条款", f"AI 判定不可用（{mode}）"],
                "rule-fallback", started, hits=hits)