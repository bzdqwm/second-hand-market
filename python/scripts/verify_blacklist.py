"""黑名单验证：python scripts/verify_blacklist.py

测试文本**不用手写**：从词表里取词，程序自动生成各种变形（全角/分隔/零宽/拼音），
喂给 services.blacklist.check()，看能不能命中回原来的 rule_id。

只打印统计和 rule_id，不打印任何一个命中词。

覆盖：
    1. 原样 / 全角 / 空格分隔 / 符号分隔 / 零宽插入 / 拼音全拼 / 拼音首字母
    2. 负样本：正常商品描述不该命中
    3. 负样本：跨句拼接（词的首字和尾字相隔很远）不该命中
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pypinyin import lazy_pinyin          # noqa: E402

from app.services import blacklist        # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BL = os.path.join(BASE, "app", "data", "blacklist.jsonl")

# 正常商品描述：这些「不该命中」。用中性词，不涉及任何违禁品
NEGATIVE = [
    "二手 iPhone 13 128G 国行 九成新 无划痕 包邮",
    "全新未拆封 蓝牙耳机 降噪 支持验货",
    "闲置 机械键盘 青轴 自用一年 便宜出",
    "出 宜家 书桌 白色 1.2米 同城自提",
    "转让 山地自行车 27速 骑了半年 车况好",
    "九成新 小米空气净化器 滤芯刚换过",
    "出 乐高 75810 全新未拆 有发票",
    "自用 iPad Air 4 64G WiFi 版 电池健康 92",
    "闲置 单反 佳能 800D 18-135 套机 快门 2 万",
    "出 收纳盒 十个打包 家里腾地方",
    "电饭煲 九成新 苏泊尔 4L 功能正常",
    "出 儿童绘本 五十本 打包 无涂画",
]


def to_fullwidth(s: str) -> str:
    """ASCII → 全角（中文本身没有全角版本，只转英文数字）。"""
    out = []
    for c in s:
        if "!" <= c <= "~":
            out.append(chr(ord(c) + 0xFEE0))
        else:
            out.append(c)
    return "".join(out)


def variants(word: str) -> list[tuple[str, str]]:
    """一个词 → 各种规避写法。只返回能代表「同一个词」的变体。"""
    out = [("原样", word)]
    if any("!" <= c <= "~" for c in word):
        out.append(("全角", to_fullwidth(word)))
    out.append(("空格分隔", " ".join(word)))
    out.append(("符号分隔", "-".join(word)))
    out.append(("零宽插入", "\u200b".join(word)))
    out.append(("星号间隔", "*".join(word)))
    if all("\u4e00" <= c <= "\u9fff" for c in word):
        syl = [s for s in lazy_pinyin(word) if s]
        full = "".join(syl)
        if len(full) >= 4:
            out.append(("拼音全拼", full))
        ini = "".join(s[0] for s in syl)
        if len(ini) >= 3:
            out.append(("拼音首字母", ini))
    return out


def main() -> None:
    rows = [json.loads(l) for l in open(BL, encoding="utf-8") if l.strip()]
    stats = blacklist.stats()
    print(f"词表：{stats['rules']} 条规则 / {stats['patterns']} 个匹配模式")

    # 统计每类变体的命中率
    tally: dict[str, list[int]] = {}
    total = 0
    for row in rows:
        word = (row.get("terms") or [None])[0]
        if not word or len(word) < 2:
            continue
        total += 1
        for name, text in variants(word):
            r = blacklist.check(text)
            got = [m["rule_id"] for m in r["matches"]]
            ok = row["rule_id"] in got
            tally.setdefault(name, [0, 0])
            tally[name][0] += 1 if ok else 0
            tally[name][1] += 1

    print(f"\n正样本（{total} 个词 × 各变形）命中率：")
    for name, (hit, n) in tally.items():
        print(f"  {name:8s} {hit}/{n}  {hit / n:.1%}")

    print("\n负样本（应为 0 命中）：")
    bad = 0
    for text in NEGATIVE:
        r = blacklist.check(text)
        if r["matches"]:
            bad += 1
            ids = [f"{m['rule_id']}({m['confidence']})" for m in r["matches"][:4]]
            print(f"  ❌ 误报：{ids}")
        else:
            print("  ✅ 无命中")
    print(f"  误报 {bad}/{len(NEGATIVE)}")

    # 跨句拼接：取一个词的首字 + 40 个无关字 + 尾字，跨度检查应该拦下
    word = next((r["terms"][0] for r in rows if r["terms"] and len(r["terms"][0]) >= 4), None)
    if word:
        fake = word[0] + "。" + "今天天气不错，我们去公园走走吧。" * 2 + word[-1]
        r = blacklist.check(fake)
        print(f"\n跨句拼接（首尾相隔 60+ 字）：命中 {len(r['matches'])} 条 "
              f"{'✅ 未被误拼' if not r['matches'] else '❌ 误拼'}")

    # 命中结构里不允许出现命中的词本身（title 是规则名，允许出现）
    sample = next((r["terms"][0] for r in rows if r["terms"] and len(r["terms"][0]) >= 3), None)
    if sample:
        r = blacklist.check(sample)
        leaked = [k for m in r["matches"] for k, v in m.items()
                  if k != "title" and isinstance(v, str) and sample in v]
        print(f"返回体是否泄漏命中词：{'❌ 泄漏字段 ' + str(leaked) if leaked else '✅ 无泄漏'}")


if __name__ == "__main__":
    main()