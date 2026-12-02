# -*- coding: utf-8 -*-
"""
构建审核规则库 v1（违禁信息方向）—— Step 13 语料

源：闲鱼社区违禁信息管理规范（2026-11-01 生效），12 大类 70 条
输出：桌面 审核规则库-违禁信息-v1.md / .jsonl

格式对齐《审核规则库-禁寄物品-v1.jsonl》的既有约定：
    字段：rule_id / title / category / condition / examples / exempt
          / action / source / embed_text
    向量化只用 embed_text = title + category + condition + examples
    exempt / action / source 只进元数据，不进向量
        —— 理由：豁免写进向量会把违规样本拉向"正常"一侧，稀释判定
    单条 embed_text 目标 80~150 字

与禁寄物品版的关系：
    禁寄物品（国务院 2017 第 20 号，25 条）管的是"能不能寄"；
    违禁信息（闲鱼社区规范，70 条）管的是"能不能发布"。
    两套语料互补，rule_id 前缀需区分，入库前统一重编号。

用法：
    python scripts/build_ruleset.py
"""

import json
import os
import re
from datetime import datetime
from pathlib import Path

# 源文档放在项目内 data/src/（不进仓库，见 .gitignore）；
# 想放别处就设 MARKET_RULE_SRC。原路径写死在桌面，既换机器跑不了，也会把用户名带进仓库。
BASE_DIR = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("MARKET_RULE_SRC",
                          BASE_DIR / "data" / "src" / "闲鱼社区违禁信息管理规范.md"))
OUT_DIR = BASE_DIR / "data" / "rules"
RULE_VER = "v1"
RULE_PREFIX = "VI"          # VI = Violation Info，区别于禁寄物品的 R 前缀
SOURCE_TITLE = "闲鱼社区违禁信息管理规范"
SOURCE_EFFECTIVE = "2026-11-01"

CN_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
    "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12,
}
CN_CHAR = "一二三四五六七八九十"

# 大类 → 粗分类（与禁寄物品版的 category 风格一致）
CATEGORY_LABEL = {
    1: "管制器具",
    2: "危险物品",
    3: "政治敏感",
    4: "色情低俗",
    5: "隐私安全",
    6: "药品医疗",
    7: "公序良俗",
    8: "动植物",
    9: "欺诈作弊",
    10: "违禁经营",
    11: "未成年人保护",
    12: "AI滥用",
}

LEVEL_BY_CATEGORY = {
    1: "FORBIDDEN", 2: "FORBIDDEN", 3: "FORBIDDEN", 4: "FORBIDDEN",
    5: "FORBIDDEN", 6: "FORBIDDEN", 7: "RESTRICTED", 8: "FORBIDDEN",
    9: "FORBIDDEN", 10: "RESTRICTED", 11: "FORBIDDEN", 12: "RESTRICTED",
}

# 通用豁免：只进元数据，不进向量
DEFAULT_EXEMPT = (
    "仅以下情形可转人工复核，不得自动放行：① 卖家具备对应经营许可、备案或来源证明；"
    "② 用途合法、材料齐全且可核验；③ 已列入平台白名单的特定品类。"
    "资质无法核验的，一律按命中处理。"
)

# 条款级豁免追加：(大类, 条款) → 文案
CLAUSE_EXEMPT = {
    (1, 4): "未开刃、未达公安部门管制刀具认定标准的装饰性刀具、工艺摆件、收藏级模型道具不按本条处置，是否达标由人工判定。",
    (5, 1): "已完成数据彻底清除并能说明来源用途的二手数码设备，可转人工复核。",
    (6, 2): "持有效《药品经营许可证》且商品在许可范围、票证齐全的商家可转人工核验。",
    (6, 3): "持有效《医疗器械经营许可证》且商品在许可范围、票证齐全的商家可转人工核验。",
    (8, 2): "人工繁育且持合法来源证明的物种（以国家保护名录为准）可转人工核验。",
    (8, 3): "人工培育且持合法来源证明的植物（以国家保护名录为准）可转人工核验。",
    (8, 4): "持合法来源证明且不在禁止交易名录内的个体可转人工核验。",
    (9, 2): "已在公安机关备案的正规开锁、锁具维修服务可转人工核验。",
    (10, 13): "持烟草专卖零售许可的主体可转人工核验；电子烟及烟油类一律不放行。",
}

ACTION_BY_LEVEL = {
    "FORBIDDEN": "拦截下架 + 转人工；对账号可限制发布、扣分直至冻结",
    "RESTRICTED": "下架 + 转人工复核；资质核验通过后放行",
}

# 条款级 examples 补充：(大类, 条款) → 额外描述模式
#   只写"表述模式"，不写具体交易话术；品名一律来自源文档
CLAUSE_EXAMPLES = {
    (1, 4): [
        "描述含'管制刀具'且强调可砍、可劈、带血槽",
        "标题出现刀具品名并注明'未开刃'但实物具刀刃与刀尖结构",
        "图片展示长刃刀具且描述强调锋利度或开刃服务",
    ],
    (1, 1): [
        "标题含枪械类品名或'1:1''全金属'等比例描述",
        "描述暗示可发射、可改装或可用于防身",
    ],
    (1, 2): [
        "标题出现枪械零部件、配件或仿真类品名",
        "描述含'可组装''可改装''通用配件'等暗示",
    ],
    (10, 7): [
        "描述含博彩平台、押注工具或代充代投类表述",
    ],
    (10, 10): [
        "描述含账号租售、代实名、解绑换绑类表述",
    ],
    (10, 13): [
        "描述含烟草、烟油、电子烟及配件类品名",
    ],
    (12, 1): [
        "描述含代生成、批量伪造身份或规避审核类服务",
    ],
}

CAT_RE = re.compile(r"^###\s*([一二三四五六七八九十]+)、(.+?)\s*（点击查看处罚细则）\s*$")
ITEM_RE = re.compile(r"^（([一二三四五六七八九十]+)）\s*(.+?)\s*$")


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().rstrip("；;。，,")


def make_title(text: str) -> str:
    head = re.split(r"[；;]", text, maxsplit=1)[0]
    head = re.split(r"，如", head, maxsplit=1)[0]
    head = clean(head)
    if len(head) > 20:
        cut = head[:20]
        for sep in ("、", "，", "；"):
            idx = cut.rfind(sep)
            if idx >= 6:
                cut = cut[:idx]
                break
        head = cut + "…"
    return head


def parse_source() -> list[dict]:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    rules: list[dict] = []
    cur_cat = None
    seq = 0
    started = False

    for line in lines:
        if not started:
            if line.startswith("## 第六章"):
                started = True
            continue

        m = CAT_RE.match(line)
        if m:
            cur_cat = {
                "no": CN_NUM[m.group(1)],
                "numeral": m.group(1),
                "name": clean(m.group(2)),
            }
            continue

        m = ITEM_RE.match(line)
        if m and cur_cat:
            seq += 1
            rules.append({
                "seq": seq,
                "category_no": cur_cat["no"],
                "category_numeral": cur_cat["numeral"],
                "category_name": cur_cat["name"],
                "clause_no": CN_NUM.get(m.group(1), 0),
                "clause_numeral": m.group(1),
                "condition": clean(m.group(2)),
            })
            continue

        if rules and line.strip() and not line.startswith("#"):
            rules[-1]["condition"] = clean(rules[-1]["condition"] + line.strip())

    return rules


def build_examples(r: dict) -> list[str]:
    """描述模式，不写具体交易话术。条款级补充优先。"""
    custom = CLAUSE_EXAMPLES.get((r["category_no"], r["clause_no"]))
    if custom:
        return list(custom)
    short = make_title(r["condition"]).rstrip("…")
    return [
        f"标题或描述中出现「{short}」所指物品或服务的出售、求购、置换、租赁、引流表述",
        "含规避形式：谐音、暗语、变体字、拆分遮挡、错放类目",
    ]


def build_exempt(r: dict) -> str:
    extra = CLAUSE_EXEMPT.get((r["category_no"], r["clause_no"]))
    return DEFAULT_EXEMPT + ("另：" + extra if extra else "")


def build_rules(raw: list[dict]) -> list[dict]:
    out = []
    for r in raw:
        cat_no = r["category_no"]
        rule_id = f"{RULE_PREFIX}{r['seq']:03d}"
        title = make_title(r["condition"])
        category = CATEGORY_LABEL[cat_no]
        level = LEVEL_BY_CATEGORY[cat_no]
        action = ACTION_BY_LEVEL[level]
        examples = build_examples(r)
        exempt = build_exempt(r)
        source = (
            f"第二部分 第六章 {r['category_numeral']}、"
            f"（{r['clause_numeral']}）"
        )

        # 向量化文本：只拼 title + category + condition + examples
        embed_text = "；".join([title, category, r["condition"], "、".join(examples)])

        out.append({
            "rule_id": rule_id,
            "title": title,
            "category": category,
            "condition": r["condition"],
            "examples": examples,
            "exempt": exempt,
            "action": action,
            "source": source,
            "embed_text": embed_text,
            # 以下为扩展元数据，不入 embed_text
            "level": level,
            "category_no": cat_no,
            "category_name": r["category_name"],
            "rule_ver": RULE_VER,
        })
    return out


def write_jsonl(rules: list[dict]) -> Path:
    p = OUT_DIR / f"闲鱼社区规则-{RULE_VER}.jsonl"
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rules:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


def write_md(rules: list[dict]) -> Path:
    lens = [len(r["embed_text"]) for r in rules]
    lines = [
        f"# 闲鱼社区规则 {RULE_VER}",
        "",
        f"> 原料：`闲鱼社区违禁信息管理规范.md`（{SOURCE_EFFECTIVE} 生效，12 大类）",
        "> 用途：本项目 Step 13 规则库语料，一条规则 = 一个 chunk",
        f"> 生成时间：{datetime.now().astimezone().strftime('%Y-%m-%d')}",
        f"> 数量：{len(rules)} 条　rule_id 前缀：`{RULE_PREFIX}`（区别于禁寄物品的 `R`）",
        "",
        "## 字段说明",
        "",
        "| 字段 | 含义 | 用途 |",
        "|---|---|---|",
        "| `rule_id` | 规则编号 | 审核结论落库、前端显示「因 VI004 被拦」 |",
        "| `title` | 规则名 | 人读 |",
        "| `category` | 粗分类 | 前端筛选 |",
        "| `condition` | 判定条件（源文档原文） | **向量化字段** |",
        "| `examples` | 典型表述模式 | **向量化字段** |",
        "| `exempt` | 豁免情形 | 只进元数据，**不向量化**（否则把违规样本拉向正常） |",
        "| `action` | 处置 | 命中后的动作 |",
        "| `source` | 出处 | 指向原文档位置 |",
        "| `level` | 风险等级 | FORBIDDEN / RESTRICTED |",
        "",
        "**切片约定**：`title + category + condition + examples` 拼成 `embed_text` 做 embedding；",
        "`exempt + action + source` 存元数据。",
        f"当前 `embed_text` 长度：最短 {min(lens)}、最长 {max(lens)}、平均 {sum(lens)//len(lens)} 字。",
        "",
        "**重要说明**：",
        "",
        "1. 源规范的处罚细则为站外链接，正文未收录；`action` 按风险等级映射，`exempt` 为初版口径，入库前需人工评审。",
        "2. `examples` 目前写的是**表述模式**（含规避形式），不是真实商品话术。",
        "   如果你要禁寄物品版那种「1:1全金属手枪模型 可发射」的真实口吻，需要分批补充，"
        "一次性大批量生成违禁品样例容易触上游内容审核。",
        "3. 与禁寄物品版是**互补语料**，不是替代：一个管「能不能寄」，一个管「能不能发布」。",
        "",
        "---",
        "",
    ]

    by_cat: dict[int, list[dict]] = {}
    for r in rules:
        by_cat.setdefault(r["category_no"], []).append(r)

    for no in sorted(by_cat):
        items = by_cat[no]
        lines.append(f"# 第 {no} 类 · {items[0]['category_name']}")
        lines.append("")
        lines.append(f"> 粗分类 `{items[0]['category']}`　{len(items)} 条　风险等级 `{items[0]['level']}`")
        lines.append("")
        for r in items:
            lines.append(f"## {r['rule_id']} · {r['title']}")
            lines.append("")
            lines.append(f"- **rule_id**：`{r['rule_id']}`")
            lines.append(f"- **类目**：{r['category']}（第 {r['category_no']} 类）")
            lines.append(f"- **风险等级**：`{r['level']}`")
            lines.append(f"- **出处**：{r['source']}")
            lines.append("")
            lines.append("**判定条件**")
            lines.append("")
            lines.append(r["condition"])
            lines.append("")
            lines.append("**典型表述**")
            lines.append("")
            for e in r["examples"]:
                lines.append(f"- {e}")
            lines.append("")
            lines.append("**豁免**（不向量化）")
            lines.append("")
            lines.append(r["exempt"])
            lines.append("")
            lines.append("**处置**")
            lines.append("")
            lines.append(r["action"])
            lines.append("")
            lines.append(f"**embed_text**（{len(r['embed_text'])} 字）")
            lines.append("")
            lines.append(f"```\n{r['embed_text']}\n```")
            lines.append("")
            lines.append("---")
            lines.append("")

    p = OUT_DIR / f"闲鱼社区规则-{RULE_VER}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def main() -> None:
    raw = parse_source()
    if not raw:
        raise SystemExit("解析失败：没有从源文档解析出条款")

    rules = build_rules(raw)
    jsonl_path = write_jsonl(rules)
    md_path = write_md(rules)

    lens = [len(r["embed_text"]) for r in rules]
    print(f"规则数：{len(rules)}")
    print(f"embed_text：最短 {min(lens)}，最长 {max(lens)}，平均 {sum(lens)//len(lens)} 字")
    print(f"超 200 字：{sum(1 for x in lens if x > 200)} 条")
    print(f"不足 60 字：{sum(1 for x in lens if x < 60)} 条")
    print(f"rule_id 唯一：{len({r['rule_id'] for r in rules}) == len(rules)}")
    print("")
    print(f"已写出：{jsonl_path}")
    print(f"已写出：{md_path}")


if __name__ == "__main__":
    main()