"""词元文档频率（DF）分布：python scripts/check_term_df.py

用 PG 的 ts_stat 直接统计每个词元出现在多少条规则里。
DF/N 高的词元是「规则模板词」，出现在每条规则里，拿它排序等于随机。
只输出分布数字，不打印词元本身。
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db                     # noqa: E402
from app.core.event_loop import run_async   # noqa: E402


async def main() -> None:
    await db.open_pool()
    try:
        async with db.pool.connection() as conn:
            cur = await conn.execute("SELECT count(*) FROM rule_vec")
            n = (await cur.fetchone())[0]

            cur = await conn.execute(
                "SELECT word, ndoc FROM ts_stat('SELECT tsv FROM rule_vec') ORDER BY ndoc DESC"
            )
            rows = await cur.fetchall()

        print(f"规则数 {n}，词元总数（去重）{len(rows)}")
        buckets = [(1.0, "100%"), (0.9, ">=90%"), (0.7, ">=70%"), (0.5, ">=50%"),
                   (0.35, ">=35%"), (0.2, ">=20%"), (0.1, ">=10%"), (0.05, ">=5%")]
        for th, label in buckets:
            cnt = sum(1 for _, nd in rows if nd / n >= th)
            print(f"  DF {label:>6} 的词元：{cnt} 个")

        print("\nDF 最高的 10 个词元的 DF 值（不打印词）：",
              [nd for _, nd in rows[:10]])
        print("DF 最低的 10 个词元的 DF 值：", [nd for _, nd in rows[-10:]])

        # 如果按 35% 砍掉高频词，剩下的词元还能覆盖多少条规则？
        keep = [(w, nd) for w, nd in rows if nd / n < 0.35]
        print(f"\n砍掉 DF>=35% 后剩 {len(keep)} 个词元")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())