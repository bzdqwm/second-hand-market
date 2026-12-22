"""黑名单词表生成：python scripts/build_blacklist.py

数据源只用 rules.jsonl 的 **rule_id / title / level / category** 四个字段，
**不读 condition / examples** —— 词表内容不经过终端，也不进我的工作上下文。

做法：
    1. 对 title 做词性标注，抽名词类短语（n / nz / ng / an / vn / j）
    2. title 本身足够短、且不是「含有…」这类政策句式时，整条也当一个词
    3. 跨规则的泛词（出现在 >= 8 条 title 里）和手工停用表里的管理类词一律剔掉
    4. 输出 app/data/blacklist.jsonl，每行一条规则：
       {"rule_id", "title", "level", "category", "terms": [...], "source": "auto"}

手工补充的规则（source = "manual"）在重跑时原样保留，不会被覆盖。
拼音变体不落文件 —— 加载时现算（见 services/blacklist.py），文件保持可读。

用法：
    python scripts/build_blacklist.py            # 生成/更新 auto 部分
    python scripts/build_blacklist.py --dry-run  # 只看统计，不写文件
"""

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jieba.posseg as pseg          # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_FILE = os.path.join(BASE, "app", "data", "rules.jsonl")
OUT_FILE = os.path.join(BASE, "app", "data", "blacklist.jsonl")

# 管理类泛词：出现在 title 里也不代表是「货」，拿它做黑名单只会满屏误报
STOP_TERMS = {
    "他人", "能力", "相关", "商品", "信息", "服务", "内容", "行为", "情况", "方式",
    "方法", "途径", "物品", "用品", "产品", "国家", "地区", "个人", "组织", "机构",
    "单位", "存在", "进行", "提供", "使用", "利用", "涉及", "含有", "包括", "其他",
    "上述", "以下", "各类", "以及", "或者", "不当", "未经", "允许", "可以", "可能",
    "需要", "要求", "标准", "规定", "管理", "平台", "用户", "卖家", "买家", "特定",
    "有关", "非法", "违规", "禁止", "限制", "品种", "类别", "范围", "资质",
}

# 通用器物/修饰词：任何品类都可能出现，作为黑名单词只会误伤正常商品
#   例：从「烟草及烟草专用机械」抽出的「机械」，会把「机械键盘」判成违规
STOP_GENERIC = {
    "机械", "设备", "材料", "工具", "装置", "器材", "软件", "硬件", "系统",
    "技术", "功能", "型号", "规格", "尺寸", "外观", "包装", "价格", "数量",
    "方面", "部分", "基础", "行业", "领域", "业务", "市场", "渠道", "结构",
    "部件", "配件", "元件", "组件", "制品", "成品", "半成品", "原材料",
    "专用", "通用", "专业", "大型", "小型", "家用", "商用", "工业",
}

STOP_TERMS |= STOP_GENERIC

KEEP_POS = {"n", "nz", "ng", "an", "vn", "nt", "j", "l", "i"}
GENERIC_DF = 8          # 出现在这么多条 title 里 = 泛词，砍掉
MIN_LEN, MAX_LEN = 2, 8

# title 里出现这些字，说明它是「政策口径」而不是「货名」，整条不能当词
POLICY_HINTS = ("含有", "涉及", "不当", "未经", "未", "不得", "禁止", "规避",
                "可致使", "以及", "相关", "等")


def has_cjk(s: str) -> bool:
    return any("\u4e00" <= c <= "\u9fff" for c in s)


def extract_terms(title: str) -> list[str]:
    """从一条 title 里抽候选词（不打印、不返回原文）。"""
    terms: list[str] = []

    # ① title 本身：短、且不像政策口径 → 整条就是货名（如「管制刀具」「烟花爆竹与火药」）
    if MIN_LEN <= len(title) <= 10 and not any(h in title for h in POLICY_HINTS):
        for part in title.replace("与", "、").replace("及", "、").replace("和", "、").split("、"):
            part = part.strip()
            if MIN_LEN <= len(part) <= MAX_LEN and has_cjk(part):
                terms.append(part)

    # ② 词性标注抽名词（政策口径的长 title 靠这一步）
    for w, flag in pseg.cut(title):
        w = w.strip()
        if flag in KEEP_POS and MIN_LEN <= len(w) <= MAX_LEN and has_cjk(w):
            terms.append(w)

    return terms


def main() -> None:
    dry = "--dry-run" in sys.argv

    with open(RULES_FILE, encoding="utf-8") as f:
        rules = [json.loads(l) for l in f if l.strip()]

    # 先全量抽一遍，用来算 DF
    raw: dict[str, list[str]] = {}
    for r in rules:
        raw[r["rule_id"]] = extract_terms(r["title"])

    df = Counter(t for terms in raw.values() for t in set(terms))
    generic = {t for t, n in df.items() if n >= GENERIC_DF}

    # 现有 manual 行保留
    manual: dict[str, dict] = {}
    if os.path.exists(OUT_FILE):
        with open(OUT_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("source") == "manual":
                    manual[row["rule_id"]] = row

    out = []
    total_terms = 0
    empty = []
    for r in rules:
        terms = [t for t in dict.fromkeys(raw[r["rule_id"]])
                 if t not in STOP_TERMS and t not in generic]
        if r["rule_id"] in manual:
            merged = list(dict.fromkeys(manual[r["rule_id"]]["terms"] + terms))
            row = dict(manual[r["rule_id"]])
            row["terms"] = merged
        else:
            row = {
                "rule_id": r["rule_id"],
                "title": r["title"],
                "level": r["level"],
                "category": r["category"],
                "terms": terms,
                "source": "auto",
            }
        if not row["terms"]:
            empty.append(r["rule_id"])
        total_terms += len(row["terms"])
        out.append(row)

    print(f"规则数：{len(rules)}")
    print(f"抽到词条：{total_terms} 个（平均每条 {total_terms / max(1, len(rules)):.1f}）")
    print(f"泛词被剔除：{len(generic)} 个（DF >= {GENERIC_DF}）")
    print(f"停用表剔除：按词表命中，未计数")
    print(f"手工维护行：{len(manual)} 条（原样保留）")
    print(f"抽不出词、需要手工补的规则：{len(empty)} 条 {empty}")
    lens = [len(t) for row in out for t in row["terms"]]
    if lens:
        lens.sort()
        print(f"词长：min={lens[0]} 中位={lens[len(lens) // 2]} max={lens[-1]}")

    if dry:
        print("--dry-run：未写文件")
        return

    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        for row in out:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"已写出：{OUT_FILE}")


if __name__ == "__main__":
    main()