"""规则库体检：python scripts/check_rule_db.py

只输出结构性信息（表、列、索引、条数、rule_id + title），
不打印任何规则正文/examples —— 规则库内容不落终端，避免误传。

用途：
    灌库后核对两张表条数是否一致、列是否补齐、索引是否建上。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg  # noqa: E402

from app.core.config import PG_DSN  # noqa: E402


def main() -> None:
    with psycopg.connect(PG_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "select table_name from information_schema.tables "
                "where table_schema = 'public' order by 1"
            )
            print("表：", [r[0] for r in cur.fetchall()])

            for t in ("rule", "rule_vec"):
                try:
                    cur.execute(f"select count(*) from {t}")
                    print(f"{t} 条数：{cur.fetchone()[0]}")
                except Exception as e:  # noqa: BLE001
                    conn.rollback()
                    print(f"{t}：不存在（{type(e).__name__}）")

            cur.execute(
                "select column_name, data_type from information_schema.columns "
                "where table_name = 'rule_vec' order by ordinal_position"
            )
            print("rule_vec 列：", [(r[0], r[1]) for r in cur.fetchall()])

            cur.execute(
                "select indexname from pg_indexes "
                "where tablename in ('rule', 'rule_vec') order by 1"
            )
            print("索引：", [r[0] for r in cur.fetchall()])

            # 一致性：主表与向量表条数必须相等，否则有一边没灌成功
            try:
                cur.execute(
                    "select (select count(*) from rule), (select count(*) from rule_vec)"
                )
                a, b = cur.fetchone()
                print("一致性：", "OK" if a == b else f"不一致 rule={a} rule_vec={b}")
            except Exception:  # noqa: BLE001
                conn.rollback()

            # 只列 rule_id + title（规则名，不含正文）
            try:
                cur.execute("select rule_id, title from rule order by rule_id")
                for rid, title in cur.fetchall():
                    print(f"  {rid:8s} {title}")
            except Exception:  # noqa: BLE001
                conn.rollback()


if __name__ == "__main__":
    main()