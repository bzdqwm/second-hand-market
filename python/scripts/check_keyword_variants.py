"""关键词路细分诊断：python scripts/check_keyword_variants.py

三个假设，一次验完（只输出数字和 rule_id）：
  H1 examples[0] 和 examples[1] 的召回差距（后者的说法更「变体」）
  H2 ts_rank_cd 对长文档有惩罚，导致短规则抢排名
  H3 命中自己失败时，是被哪条规则抢走了、两条的 tsv 词元数差多少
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

SQL = """
    SELECT rule_id, ts_rank_cd(tsv, to_tsquery('simple', %s)) AS rank
    FROM rule_vec
    WHERE tsv @@ to_tsquery('simple', %s)
    ORDER BY rank DESC LIMIT 10
"""


async def main() -> None:
    rows = [json.loads(l) for l in open(RULES_FILE, encoding="utf-8") if l.strip()]
    await db.open_pool()
    try:
        async with db.pool.connection() as conn:
            cur = await conn.execute("SELECT rule_id, length(tsv::text) FROM rule_vec")
            tsv_len = {r[0]: r[1] for r in await cur.fetchall()}

            for idx in (0, 1, 2):
                ranks, fails = [], []
                for r in rows:
                    exs = r.get("examples") or []
                    if len(exs) <= idx:
                        continue
                    terms = [t for t in tokenize(exs[idx]).split() if t]
                    if not terms:
                        ranks.append(None)
                        continue
                    ts = " | ".join(f"'{t}'" for t in terms)
                    cur = await conn.execute(SQL, (ts, ts))
                    got = [x[0] for x in await cur.fetchall()]
                    pos = got.index(r["rule_id"]) + 1 if r["rule_id"] in got else None
                    ranks.append(pos)
                    if pos is None or pos > 3:
                        fails.append((r["rule_id"], got[:3]))

                n = len(ranks)
                v = [x for x in ranks if x]
                print(f"examples[{idx}]：n={n}  @1={sum(1 for x in v if x==1)/n:.3f}  "
                      f"@3={sum(1 for x in v if x<=3)/n:.3f}  "
                      f"完全未召回={sum(1 for x in ranks if x is None)/n:.3f}")

                # H2：失败案例里，自己 tsv 长度 vs 抢走位子的规则长度
                if fails and idx == 0:
                    mine = [tsv_len[f[0]] for f in fails]
                    steal = [tsv_len.get(f[1][0], 0) for f in fails]
                    print(f"  失败 {len(fails)} 条：自己 tsv 中位长度={statistics.median(mine)}，"
                          f"抢走第一的规则 tsv 中位长度={statistics.median(steal)}")
                    for rid, got in fails[:8]:
                        print(f"    {rid} (tsv={tsv_len.get(rid,0)}) → {got}")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())