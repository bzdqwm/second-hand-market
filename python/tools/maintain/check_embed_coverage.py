"""embed_text 覆盖率：python scripts/check_embed_coverage.py

假设：语料里的 embed_text 是手拼的，可能只包含了部分 examples；
这样 examples[1] 的词元在 tsv 里根本不存在，关键词路自然召不回自己。

统计每个 example 的词元有多少出现在该条 embed_text 里，只输出比例。
"""

import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.rule import tokenize      # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_FILE = os.path.join(BASE, "app", "data", "rules.jsonl")


def main() -> None:
    rows = [json.loads(l) for l in open(RULES_FILE, encoding="utf-8") if l.strip()]
    per_idx: dict[int, list[float]] = {}
    full = 0          # embed_text 里包含全部 examples 的规则数

    for r in rows:
        emb_terms = set(tokenize(r["embed_text"]).split())
        exs = r.get("examples") or []
        all_in = True
        for i, ex in enumerate(exs):
            terms = [t for t in tokenize(ex).split() if t]
            if not terms:
                continue
            cov = sum(1 for t in terms if t in emb_terms) / len(terms)
            per_idx.setdefault(i, []).append(cov)
            if i > 0 and cov < 0.6:
                all_in = False
        if all_in:
            full += 1

    print(f"规则数：{len(rows)}，examples 全部被 embed_text 覆盖的：{full} 条")
    for i in sorted(per_idx):
        v = per_idx[i]
        print(f"examples[{i}]：n={len(v)} 词元覆盖率 中位={statistics.median(v):.3f} "
              f"p10={sorted(v)[int(len(v)*0.1)]:.3f} 低于0.6的={sum(1 for x in v if x < 0.6)} 条")

    # 同一规则内，examples 之间词元重合度（判断它们是不是真的「同一件事的两种说法」）
    sims = []
    for r in rows:
        exs = r.get("examples") or []
        if len(exs) < 2:
            continue
        a = set(tokenize(exs[0]).split())
        b = set(tokenize(exs[1]).split())
        if a and b:
            sims.append(len(a & b) / len(a | b))
    if sims:
        print(f"\nexamples[0] vs [1] 的 Jaccard 中位={statistics.median(sims):.3f}"
              f"（低说明两者根本不是在说同一件事）")


if __name__ == "__main__":
    main()