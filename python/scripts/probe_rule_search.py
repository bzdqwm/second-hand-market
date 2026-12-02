"""规则检索手动探针：python scripts/probe_rule_search.py "武士刀 刀刃60cm 纯装饰"

为什么要有这个脚本：灌完库先人工看一眼召回对不对，
比直接开服务调接口快得多，也不占端口。

输出：每路各自的原始名次/相似度/覆盖词元数，方便看融合是不是按预期工作。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db, embedding              # noqa: E402
from app.core.event_loop import run_async       # noqa: E402
from app.dao import rule_dao                    # noqa: E402
from app.services import rule as rule_service   # noqa: E402
from app.services.rule import tokenize          # noqa: E402


async def main(queries: list[str]):
    await db.open_pool()
    try:
        await __import__("asyncio").to_thread(embedding.load_model)
        for q in queries:
            res = await rule_service.search(q, per_way_k=5)
            print("=" * 74)
            print(f"查询：{q}")
            print(f"召回：向量 {res.vec_hits} 条 / 关键词 {res.kw_hits} 条 / 耗时 {res.took_ms}ms")

            vec_rows = await rule_dao.search_vector((await embedding.encode([q]))[0], 5, 0.0)
            kw_rows = await rule_dao.search_keyword(tokenize(q), 5)
            print("  原始两路：")
            print("    向量：", " ".join(f"{r[0]}({float(r[2]):.3f})" for r in vec_rows) or "无")
            print("    关键词：", " ".join(f"{r[0]}(cover={int(r[1])})" for r in kw_rows) or "无")
            print("    分词：", tokenize(q))

            for h in res.hits:
                print(f"  {h.rule_id:7s} {h.title[:22]:24s} score={h.score:.5f} by={h.by:8s} "
                      f"vec#{h.vec_rank} kw#{h.kw_rank} 豁免={'有' if h.exempt else '无'}")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    args = sys.argv[1:] or ["武士刀 刀刃60cm 纯装饰"]
    run_async(main(args))