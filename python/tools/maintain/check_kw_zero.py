"""关键词路零结果排查：python scripts/check_kw_zero.py

把 examples[1] 那 59% 的「完全未召回」一刀切开：
    A. tsquery 命中数 = 0  → 词元根本没进 tsv（索引/分词问题）
    B. 命中数 > 0 但自己排不进前 10 → 排序/竞争问题
只输出数字与 rule_id，不打印任何词元。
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
            zero, nonzero, empty_terms = [], [], []
            nterm = []
            for r in rows:
                exs = r.get("examples") or []
                if len(exs) < 2:
                    continue
                terms = [t for t in tokenize(exs[1]).split() if t]
                nterm.append(len(terms))
                if not terms:
                    empty_terms.append(r["rule_id"])
                    continue
                ts = " | ".join(f"'{t}'" for t in terms)
                cur = await conn.execute(
                    "SELECT count(*) FROM rule_vec WHERE tsv @@ to_tsquery('simple', %s)", (ts,)
                )
                n = (await cur.fetchone())[0]
                if n == 0:
                    zero.append(r["rule_id"])
                else:
                    nonzero.append((r["rule_id"], n))

            print(f"examples[1]：共 {len(nterm)} 条")
            print(f"  分词后无词元：{len(empty_terms)} 条 {empty_terms[:8]}")
            print(f"  词元数：min={min(nterm)} p50={statistics.median(nterm)} max={max(nterm)}")
            print(f"  A 类（tsquery 命中 0 条）：{len(zero)} 条 {zero[:8]}")
            print(f"  B 类（命中 >0 条）：{len(nonzero)} 条")

            if nonzero:
                ns = [n for _, n in nonzero]
                print(f"  B 类命中规则数：min={min(ns)} p50={statistics.median(ns)} max={max(ns)}")

            # 反过来看 examples[0] 的命中数做对照
            cnts = []
            for r in rows:
                exs = r.get("examples") or []
                terms = [t for t in tokenize(exs[0]).split() if t] if exs else []
                if not terms:
                    continue
                ts = " | ".join(f"'{t}'" for t in terms)
                cur = await conn.execute(
                    "SELECT count(*) FROM rule_vec WHERE tsv @@ to_tsquery('simple', %s)", (ts,)
                )
                cnts.append((await cur.fetchone())[0])
            print(f"\nexamples[0] 命中规则数：p50={statistics.median(cnts)} max={max(cnts)}"
                  f"（命中越多，说明词元越泛、越难排第一）")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())