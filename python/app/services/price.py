"""参考价（Step 15 / P3）。

纯检索 + 统计，**不调大模型**：
    标题 → 向量 → 找语义相近的商品 → 取它们冗余在 item_vec 里的价格 → 算分位数

为什么不上 LLM：
    「同类商品卖多少钱」是统计问题，不是生成问题。让模型看一堆价格去"感觉"一个数字，
    既慢又可能瞎编，而且每一次都要花钱；算分位数是确定性的，几毫秒出结果。

三级兜底（规格表要求）：
    ① SOLD    已售出商品的价格 —— 最可信，是真成交过的
    ② ON_SALE 在售商品的标价   —— 次之，卖家想卖多少不等于能卖多少
    ③ NONE    都没有           —— 返回 null，绝不编数字

没用到的状态（PENDING_AUDIT / OFF_SALE / REJECTED）一律跳过：
    待审核的还没过审，下架的可能改过价，拿它们统计会污染结果。
"""

import logging
import statistics
import time
from functools import partial

from app.dao import item_dao
from app.schemas.price import PriceHit, PriceResponse
from app.services import retrieval

log = logging.getLogger("market.price")

# 相似度下限。bge-m3 对「iPhone 13 128G」和「iPhone 13 256G」能到 0.95+，
# 对「相机」和「相机包」大概 0.6 上下。0.55 能在「同型号不同配置」和「跨品类噪声」之间切开。
# 调低会混进不相关商品把区间拉宽，调高则冷门型号一条都召不回来。
MIN_SIM = 0.55

# 相对阈值：只保留「和最像那条差距不大」的候选。
# 光靠绝对阈值挡不住跨品牌噪声——实测查「佳能 EOS R6」时，
# 尼康 Z6（0.74）、索尼 A7M4（0.64）都能过 0.55，因为它们共享「全画幅微单 单机身」这串词，
# 结果区间被拉到 [7800, 12000]，完全失真。
# 以 top 相似度为基准再切一刀，同型号不同成色/容量的（比值 0.95+）会留下，
# 换个牌子的（比值 0.85 以下）会被丢掉。
RELATIVE_RATIO = 0.90

# 参与统计的商品最多展示几条（只是排查用，统计用的是全部）
HIT_PREVIEW = 10

# 兜底顺序 = 可信度顺序
LEVELS = ("SOLD", "ON_SALE")


async def estimate(title: str, category_id: int | None = None,
                   top_k: int = 20, min_sim: float = MIN_SIM) -> PriceResponse:
    """估一个参考价区间。没数据返回 NONE，绝不编。"""
    started = time.perf_counter()
    text = (title or "").strip()
    if not text:
        return _none(started)

    # 编码 + 第一级（SQL 里）+ 第二级（相对阈值）全交给公共骨架
    rows = await retrieval.recall(
        text,
        partial(item_dao.search_similar, category_id=category_id),
        top_k=top_k,
        min_sim=min_sim,
        relative_ratio=RELATIVE_RATIO,
    )

    if not rows:
        log.info("参考价：召回到 0 条（title=%s, category=%s）", text[:30], category_id)
        return _none(started)

    for source in LEVELS:
        # 只留这一级里状态匹配、价格合法的
        picked = [
            (rid, float(price), float(sim))
            for rid, price, status, sim in rows
            if status == source and price is not None and float(price) > 0
        ]
        if not picked:
            continue

        prices = sorted(p[1] for p in picked)
        result = PriceResponse(
            min=round(prices[0], 2),
            max=round(prices[-1], 2),
            median=round(statistics.median(prices), 2),
            sample_size=len(prices),
            source=source,
            hits=[
                PriceHit(item_id=rid, price=round(price, 2), similarity=round(sim, 4))
                for rid, price, sim in picked[:HIT_PREVIEW]
            ],
            took_ms=int((time.perf_counter() - started) * 1000),
        )
        log.info("参考价：source=%s 样本=%s 中位数=%s 区间=[%s, %s] 耗时=%sms",
                 source, result.sample_size, result.median,
                 result.min, result.max, result.took_ms)
        return result

    # 召回到了商品，但没有一条状态和价格都能用
    log.info("参考价：召回 %s 条但无可用价格（状态=%s）",
             len(rows), sorted({r[2] for r in rows}))
    return _none(started)


def _none(started: float) -> PriceResponse:
    """无数据。用 None 而不是 0，前端才能区分「没数据」和「真的 0 元」。"""
    return PriceResponse(source="NONE", took_ms=int((time.perf_counter() - started) * 1000))