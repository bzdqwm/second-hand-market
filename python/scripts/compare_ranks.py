"""排序函数横向对比：python scripts/compare_ranks.py

同一个 candidates（关键词命中范围）下，比几种排序方式的 @1/@3：
  1. ts_rank_cd（覆盖密度，当前用的）
  2. ts_rank_cd + 归一化 32（惩罚长文档）
  3. ts_rank（词频权重，不比密度）
  4. cover：命中词元个数（最朴素、与文档长度无关）
  5. cover / sqrt(tsv 长度)：命中数除以长度平方根
只输出数字，不打印任何词元或正文。
"""

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db                     # noqa: E402
from app.core.event_loop import run_async   # noqa: E402
from app.services.rule import tokenize      # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_FILE = os.path.join(BASE, "app", "data", "rules.jsonl")

ORDERS = {
    "ts_rank_cd":      "ts_rank_cd(s.tsv, to_tsquery('simple', %(q)s)) DESC",
    "ts_rank_cd_32":   "ts_rank_cd(s.tsv, to_tsquery('simple', %(q)s), 32) DESC",
    "ts_rank":         "ts_rank(s.tsv, to_tsquery('simple', %(q)s)) DESC",
    "cover":           "s.cover DESC",
    "cover_sqrt_len":  "s.cover::float / sqrt(length(s.tsv::text)) DESC",
}

SQL = """
    SELECT s.rule_id FROM (
        SELECT rule_id, tsv,
               (SELECT count(*) FROM unnest(%(terms)s::text[]) AS q(term)
                 WHERE tsv @@ to_tsquery('simple', quote_literal(q.term))) AS cover
        FROM rule_vec
        WHERE tsv @@ to_tsquery('simple', %(q)s)
    ) s
    ORDER BY {order}
    LIMIT 10
"""


async def main() -> None:
    rows = [json.loads(l) for l in open(RULES_FILE, encoding="utf-8") if l.strip()]
    await db.open_pool()
    try:
        for idx in (0, 1):
            hits = {k: [] for k in ORDERS}
            async with db.pool.connection() as conn:
                for r in rows:
                    exs = r.get("examples") or []
                    if len(exs) <= idx:
                        continue
                    terms = [t for t in tokenize(exs[idx]).split() if t]
                    if not terms:
                        continue
                    q = " | ".join(f"'{t}'" for t in terms)
                    for name, order in ORDERS.items():
                        cur = await conn.execute(
                            SQL.format(order=order), {"q": q, "terms": terms}
                        )
                        got = [x[0] for x in await cur.fetchall()]
                        pos = got.index(r["rule_id"]) + 1 if r["rule_id"] in got else 99
                        hits[name].append(pos)

            n = len(hits["ts_rank_cd"])
            print(f"\nexamples[{idx}]（n={n}）排序方式对比：")
            for name, ranks in hits.items():
                print(f"  {name:16s} @1={sum(1 for p in ranks if p == 1)/n:.3f}  "
                      f"@3={sum(1 for p in ranks if p <= 3)/n:.3f}  "
                      f"未进前10={sum(1 for p in ranks if p > 10)/n:.3f}")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())