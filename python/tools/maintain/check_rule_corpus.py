"""语料结构体检：python scripts/check_rule_corpus.py

只看**结构和条数**（长度、examples 数、字段空值、lib 分布），不打印任何正文。
用来定位「向量召回老是落到同几条规则」这类问题的根因。
"""

import json
import os
import statistics
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_FILE = os.path.join(BASE, "app", "data", "rules.jsonl")


def main() -> None:
    rows = [json.loads(l) for l in open(RULES_FILE, encoding="utf-8") if l.strip()]
    print(f"总条数：{len(rows)}")

    libs = {}
    for r in rows:
        libs[r.get("lib", "?")] = libs.get(r.get("lib", "?"), 0) + 1
    print("来源分布：", libs)

    def stats(name, vals):
        vals = sorted(vals)
        print(f"  {name}: min={vals[0]} p50={statistics.median(vals)} p90={vals[int(len(vals)*0.9)]} max={vals[-1]}")

    print("长度分布（字符）：")
    stats("embed_text", [len(r["embed_text"]) for r in rows])
    stats("condition", [len(r.get("condition") or "") for r in rows])
    stats("title", [len(r.get("title") or "") for r in rows])
    stats("exempt", [len(r.get("exempt") or "") for r in rows])
    stats("examples条数", [len(r.get("examples") or []) for r in rows])
    stats("examples字数", [sum(len(x) for x in (r.get("examples") or [])) for r in rows])

    print("\n空字段：")
    for f in ("condition", "exempt", "action", "source", "category_name"):
        empty = [r["rule_id"] for r in rows if not (r.get(f) or "").strip()]
        print(f"  {f}: {len(empty)} 条空 {empty[:8]}{'…' if len(empty) > 8 else ''}")

    print("\n最长的 8 条 embed_text（id / lib / 字数 / 标题）：")
    for r in sorted(rows, key=lambda r: -len(r["embed_text"]))[:8]:
        print(f"  {r['rule_id']:7s} {r.get('lib','?'):7s} {len(r['embed_text']):4d}  {r['title'][:20]}")

    print("\n最短的 8 条 embed_text（id / lib / 字数 / 标题）：")
    for r in sorted(rows, key=lambda r: len(r["embed_text"]))[:8]:
        print(f"  {r['rule_id']:7s} {r.get('lib','?'):7s} {len(r['embed_text']):4d}  {r['title'][:20]}")

    # 按 lib 分组的 embed_text 长度中位数：如果 VI 明显比 R 长，就是长文本 hub 的嫌疑
    print("\n按 lib 分组的 embed_text 中位长度：")
    for lib in sorted(libs):
        vals = [len(r["embed_text"]) for r in rows if r.get("lib") == lib]
        print(f"  {lib}: n={len(vals)} 中位={statistics.median(vals)}")


if __name__ == "__main__":
    main()