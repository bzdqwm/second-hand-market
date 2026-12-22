"""通用向量检索骨架（Step 15）。

抽的是「编码 → 向量召回 → 两级阈值过滤」这套被重复实现了两遍的逻辑：
    services/price.py  参考价（相似商品召回）
    services/rule.py   规则检索的向量路

统一约定：
    - 各 DAO 的检索函数签名必须是 search(vector, k, min_sim) -> list[tuple]
    - 返回的每一行，**最后一项必须是相似度**（0~1），第二级阈值靠它排序和切分

两级阈值的分工（别混：
    第一级 min_sim：固定线，管「够不够相关」。挡完全无关的（查相机召回相机包）。
                    要放宽——它是唯一一次机会，被砍掉的不会进第二级。
    第二级 ratio  ：浮动线 = top_sim × ratio，管「是不是同一个东西」。
                    挡同领域不同型号（查佳能 R6 召回尼康 Z6）——它们能过第一级，
                    但和最像那条差得太远。
"""

import logging

from app.core.embedding import encode

log = logging.getLogger("market.retrieval")

# 第一级默认值。具体服务自己的常量优先（price 0.55 / rule 0.45 各有实测依据）
DEFAULT_MIN_SIM = 0.5

# 第二级默认比例。0.9 = 只留「和最像那条差距 10% 以内」的
DEFAULT_RELATIVE_RATIO = 0.9


async def embed_query(text: str) -> list[float]:
    """查询文本 → 向量。

    各服务原本都写 `(await encode([text]))[0]`，encode 吃的是列表（支持批量），
    单条查询每次都要包一层再拆一层，抽出来省掉这个噪音。
    """
    return (await encode([text]))[0]


def trim_by_relative(rows: list[tuple], ratio: float = DEFAULT_RELATIVE_RATIO) -> list[tuple]:
    """第二级阈值：按「和最像那条的相对差距」再切一刀。

    纯函数，不查库不调模型——输入输出都是列表，几微秒的事。

    ratio 传 None / >=1 / <=0 时原样返回：调用方显式关掉第二级，
    或者传了离谱的值，都不该让结果凭空消失。
    """
    if not rows or ratio is None or ratio >= 1 or ratio <= 0:
        return rows

    top = max(float(r[-1]) for r in rows)
    if top <= 0:
        # 相似度全 <=0 说明这批数据本身有问题，别再按比例切了
        return rows

    floor = top * ratio
    kept = [r for r in rows if float(r[-1]) >= floor]

    if len(kept) < len(rows):
        log.debug("第二级阈值：top=%.4f 门槛=%.4f 保留 %s/%s 条",
                  top, floor, len(kept), len(rows))
    return kept


async def recall(query: str, search, top_k: int, min_sim: float,
                 relative_ratio: float | None = DEFAULT_RELATIVE_RATIO) -> list[tuple]:
    """完整骨架：编码 → 检索（第一级在 DAO 的 SQL 里）→ 第二级过滤。

    search 是 DAO 的检索函数，签名统一为 (vector, k, min_sim)。
    传函数而不是查表名，是因为不同表的列完全不一样（item_vec 要 price/status，
    rule_vec 要 title/category），SQL 只能留在各自 DAO 里。

    relative_ratio 传 None 就只做第一级——关键词路那种没有相似度概念的用不上第二级。
    """
    if not query or not query.strip():
        return []

    vector = await embed_query(query)
    rows = await search(vector, top_k, min_sim)
    return trim_by_relative(rows, relative_ratio)