"""把两份规则库合并成统一的 data/rules.jsonl（Step 13 的语料）。

输入：
  Desktop/闲鱼社区规则-v1.jsonl        70 条，VI 开头，字段最全
  Desktop/审核规则库-禁寄物品-v1.jsonl  25 条，R 开头，出自国务院公报附录

处理：
  1. 统一字段名与默认值（JJ 缺 category_name/category_no/level/rule_ver）
  2. 标题完全相同的合并（目前只有「管制刀具」一对），并集 examples、取更长的 exempt、拼接 source
  3. 校验：必填字段、embed_text 长度、空 examples，逐条报出问题而不是静默通过
"""
import json
import os
import sys
from pathlib import Path

# 两份源语料放项目内 data/src/（不进仓库，见 .gitignore）；
# 想放别处就设 MARKET_RULES_SRC。原路径写死在桌面，换机器跑不了，也会把用户名带进仓库。
BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(os.environ.get("MARKET_RULES_SRC", BASE_DIR / "data" / "src"))
XY = SRC_DIR / "闲鱼社区规则-v1.jsonl"
JJ = SRC_DIR / "审核规则库-禁寄物品-v1.jsonl"
OUT = BASE_DIR / "app" / "data" / "rules.jsonl"

REQUIRED = ["rule_id", "title", "category", "condition", "exempt", "action", "source", "embed_text"]


def load(path, lib):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rows.append({
            "rule_id": r["rule_id"],
            "lib": lib,
            "title": (r.get("title") or "").strip(),
            "category": r.get("category") or "",
            "category_no": r.get("category_no"),
            "category_name": r.get("category_name") or r.get("category") or "",
            "level": r.get("level") or "FORBIDDEN",
            "condition": (r.get("condition") or "").strip(),
            "examples": [x.strip() for x in (r.get("examples") or []) if x and x.strip()],
            "exempt": (r.get("exempt") or "").strip(),
            "action": (r.get("action") or "").strip(),
            "source": (r.get("source") or "").strip(),
            "embed_text": (r.get("embed_text") or "").strip(),
            "rule_ver": r.get("rule_ver") or "v1",
        })
    return rows


xy = load(XY, "XY")
jj = load(JJ, "JJ")
all_rows = xy + jj

# ---- 合并标题完全相同的规则 ----
# 注意：标题可能被截断（结尾带"…"），不同大类下会出现同名标题（如"可致使他人暂时失去反抗能力…"
# 在第 1 类和第 4 类各有其一），所以必须同时比 category_no。
# JJ 那批没有 category_no（None），视为可与任意同类标题合并。
merged_groups = []
by_title = {}
for r in all_rows:
    by_title.setdefault(r["title"], []).append(r)

out = []
for title, group in by_title.items():
    if len(group) == 1:
        out.append(group[0])
        continue

    # 按 category_no 聚类（None 归到第一个非 None 的桶里）
    buckets = []
    for r in group:
        placed = False
        for b in buckets:
            nums = {x["category_no"] for x in b if x["category_no"] is not None}
            if r["category_no"] is None or not nums or r["category_no"] in nums:
                b.append(r)
                placed = True
                break
        if not placed:
            buckets.append([r])

    for b in buckets:
        if len(b) == 1:
            out.append(b[0])
            continue
        b.sort(key=lambda x: {"XY": 0, "JJ": 1}.get(x["lib"], 9))  # XY 优先做基底（字段更全、带 level/category_no）
        base = dict(b[0])
        base["lib"] = "MERGED"
        for other in b[1:]:
            for ex in other["examples"]:
                if ex not in base["examples"]:
                    base["examples"].append(ex)
            if len(other["exempt"]) > len(base["exempt"]):
                base["exempt"] = other["exempt"]
            if len(other["condition"]) > len(base["condition"]):
                base["condition"] = other["condition"]
            if other["source"] and other["source"] not in base["source"]:
                base["source"] = f'{base["source"]}；{other["source"]}'
        merged_groups.append((title, b[0]["category_no"], [g["rule_id"] for g in b]))
        out.append(base)

# ---- 校验 ----
problems = []
for r in out:
    for f in REQUIRED:
        if not r.get(f):
            problems.append(f'{r["rule_id"]} 缺 {f}')
    n = len(r["embed_text"])
    if n < 20:
        problems.append(f'{r["rule_id"]} embed_text 过短({n}字)')
    elif n > 300:
        problems.append(f'{r["rule_id"]} embed_text 过长({n}字)')
    if not r["examples"]:
        problems.append(f'{r["rule_id"]} 没有 examples')

ids = [r["rule_id"] for r in out]
dup_ids = {i for i in ids if ids.count(i) > 1}

# ---- 输出 ----
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

lens = sorted(len(r["embed_text"]) for r in out)
ex_lens = sorted(len(r["exempt"]) for r in out)

print(f"输入：XY {len(xy)} 条 + JJ {len(jj)} 条 = {len(all_rows)} 条")
print(f"标题完全相同被合并：{len(merged_groups)} 组 {merged_groups}")
print(f"输出：{len(out)} 条 -> {OUT}")
print(f"编号前缀分布：VI={sum(1 for r in out if r['rule_id'].startswith('VI'))} "
      f"R={sum(1 for r in out if r['rule_id'].startswith('R'))}")
print(f"embed_text 字数 min/中位/max = {lens[0]}/{lens[len(lens)//2]}/{lens[-1]}，总 {sum(lens)} 字")
print(f"exempt 字数 min/中位/max = {ex_lens[0]}/{ex_lens[len(ex_lens)//2]}/{ex_lens[-1]}")
print(f"examples 条数 min/max = {min(len(r['examples']) for r in out)}/{max(len(r['examples']) for r in out)}")
print(f"level 分布：{ {lv: sum(1 for r in out if r['level'] == lv) for lv in {r['level'] for r in out} } }")
print(f"重复 rule_id：{dup_ids or '无'}")
print(f"校验问题：{len(problems)} 项")
for p in problems:
    print("  -", p)