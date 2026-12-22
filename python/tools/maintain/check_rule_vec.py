"""关键词路体检：python scripts/check_rule_vec.py

查 rule_vec 的 kw_text / tsv 是否真的灌进去了（分词、词元数、命中情况），
只输出条数、长度、rule_id，不打印任何词元或正文。
"""

import asyncio
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db                     # noqa: E402
from app.core.event_loop import run_async   # noqa: E402
from app.services.rule import tokenize      # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_FILE = os.path.join(BASE, "app", "data", "rules.jsonl")


async def main() -> None:
    rows = [json.loads(l) for l in open(RULES_FILE, encoding="utf-8") if l.strip()]
    await db.open_pool()
    try:
        async with db.pool.connection() as conn:
            cur = await conn.execute(
                """
                SELECT count(*)                                   AS n,
                       count(*) FILTER (WHERE kw_text = '')       AS empty_kw,
                       count(*) FILTER (WHERE tsv IS NULL)        AS null_tsv,
                       count(*) FILTER (WHERE length(tsv::text) = 0) AS empty_tsv
                FROM rule_vec
                """
            )
            print("rule_vec:", await cur.fetchone())

            cur = await conn.execute(
                "SELECT rule_id, kw_text, tsv::text FROM rule_vec ORDER BY rule_id"
            )
            data = await cur.fetchall()

        kwlens, tsvlens = [], []
        for _rid, kw, tsv in data:
            kwlens.append(len(kw.split()))
            tsvlens.append(len([x for x in (tsv or "").split("'") if x.strip(" :'")]))
        print(f"kw_text 词元数：min={min(kwlens)} p50={statistics.median(kwlens)} max={max(kwlens)}")
        print(f"tsv 词元数    ：min={min(tsvlens)} p50={statistics.median(tsvlens)} max={max(tsvlens)}")

        # 拿一条规则自己的 example 当查询，看关键词路能不能把它自己捞回来
        sample = next(r for r in rows if r["rule_id"] == "VI013")
        ex = sample["examples"][0]
        terms = [t for t in tokenize(ex).split() if t]
        print(f"\n样例查询（VI013 的 example）：分词后 {len(terms)} 个词元")
        if terms:
            ts_query = " | ".join(f"'{t}'" for t in terms)
            async with db.pool.connection() as conn:
                cur = await conn.execute(
                    """
                    SELECT rule_id, ts_rank_cd(tsv, to_tsquery('simple', %s)) AS rank
                    FROM rule_vec
                    WHERE tsv @@ to_tsquery('simple', %s)
                    ORDER BY rank DESC LIMIT 10
                    """,
                    (ts_query, ts_query),
                )
                hits = await cur.fetchall()
            print(f"关键词路命中 {len(hits)} 条：")
            for rid, rank in hits:
                print(f"  {rid:7s} rank={float(rank):.4f}")

        # 每条规则用自己第一个 example 查，看自己排第几（关键词路单独的能力）
        rank_list = []
        async with db.pool.connection() as conn:
            for r in rows:
                exs = r.get("examples") or []
                if not exs:
                    continue
                t = tokenize(exs[0])
                ts = " | ".join(f"'{x}'" for x in t.split() if x)
                if not ts:
                    continue
                cur = await conn.execute(
                    """
                    SELECT rule_id FROM rule_vec
                    WHERE tsv @@ to_tsquery('simple', %s)
                    ORDER BY ts_rank_cd(tsv, to_tsquery('simple', %s)) DESC
                    LIMIT 10
                    """,
                    (ts, ts),
                )
                got = [x[0] for x in await cur.fetchall()]
                rank_list.append((r["rule_id"], got.index(r["rule_id"]) + 1 if r["rule_id"] in got else None))

        hit1 = sum(1 for _, rk in rank_list if rk == 1)
        hit3 = sum(1 for _, rk in rank_list if rk and rk <= 3)
        none = [rid for rid, rk in rank_list if rk is None]
        print(f"\n关键词路自测（n={len(rank_list)}）：@1={hit1/len(rank_list):.3f} "
              f"@3={hit3/len(rank_list):.3f} 完全没召回={len(none)} 条")
        print("  完全没召回的：", none[:10])
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())