"""再补 30 条演示商品：**只做手机和笔记本**（类目 2 / 4）。

## 为什么单独一个脚本

第一批（seed_items.py）是「什么类目都有几件」，用来验证找货的通用性。
这一批是用户明确要求的「手机和电脑」，用途不一样：**压测同质商品下的排序和判断**。
同类目商品一多，「按配置推断能不能打游戏」这条逻辑才真正有区分度——
10 台游戏本和 10 台轻薄本混在一起，看它能不能把 RTX4060 和核显 分别排对。

## 数据设计的硬要求

1. **每条必须写清 CPU + 显卡 + 内存**。找货要判断「能不能跑某游戏」，
   只写「九成新自用」的话，判断逻辑没有输入，永远只能回 unknown。
2. **独显和核显要混着放**。全给游戏本就测不出区分度了。
3. **价格跨度拉大**（900 ~ 8500），让分档和预算过滤都能被触发。
4. **手机也要写芯片型号**，同理——「能不能玩原神」靠这个判断。

## 用法

    cd python
    .\\.venv\\Scripts\\python.exe ..\\scripts\\seed_phones_pcs.py

输出 scripts/seed_phones_pcs.sql，再用 mysql.exe 执行。
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTOS = HERE / "seed_photos.json"
OUT_SQL = HERE / "seed_phones_pcs.sql"

SELLER_ID = 2  # testuser

CAT_PHONE = 2   # 手机
CAT_LAPTOP = 4  # 笔记本

# (标题, 类目, 价格, 描述, 上架距今天数)
ITEMS: list[tuple[str, int, float, str, int]] = [
    # ==================== 手机（12 条） ====================
    ("iPhone 15 128G 蓝色",
     CAT_PHONE, 4500,
     "A16 芯片，6.1 寸灵动岛屏，128G。用了一年，电池健康 88%，"
     "无拆无修无进水，边框有一处很细的划痕（照片里能看出来）。"
     "带原装充电线和包装盒。", 4),

    ("iPhone 14 Pro 256G 暗紫色",
     CAT_PHONE, 4200,
     "A16 芯片，120Hz 自适应刷新率，256G。电池健康 85%，"
     "一直贴膜带壳，屏幕完好。因为换了 15 Pro 出掉。", 7),

    ("iPhone 12 64G 白色",
     CAT_PHONE, 1800,
     "A14 芯片，6.1 寸，64G。电池健康 79%（该换了，介意勿拍），"
     "屏幕无划痕，后盖有轻微使用痕迹。单机，无配件。", 12),

    ("iPhone SE 3 64G 黑色",
     CAT_PHONE, 1500,
     "A15 芯片，4.7 寸小屏，64G。性能强但屏幕小，适合当备用机或给长辈。"
     "电池健康 90%，无维修。带原装充电头。", 18),

    ("华为 Mate 60 Pro 256G 雅丹黑",
     CAT_PHONE, 4800,
     "麒麟 9000S，6.82 寸四曲屏，256G。卫星通话功能正常，"
     "电池健康 92%，无拆修。带原装充电器和数据线。", 5),

    ("华为 P60 128G 洛可可白",
     CAT_PHONE, 2800,
     "骁龙 8+ Gen1（4G），6.67 寸，128G。拍照能力强，"
     "电池健康 87%。屏幕边缘有一处细微磕痕，不影响显示。", 15),

    ("小米 14 256G 黑色",
     CAT_PHONE, 3200,
     "骁龙 8 Gen3，6.36 寸小屏旗舰，120Hz，256G。"
     "性能很强，打原神全高画质稳定。电池健康 94%，无维修记录。", 3),

    ("小米 13 128G 白色",
     CAT_PHONE, 2300,
     "骁龙 8 Gen2，6.36 寸，128G。日常使用很流畅，"
     "电池健康 89%。屏幕完好，边框有轻微磨损。带原装 67W 充电器。", 9),

    ("红米 Note 12 Turbo 256G",
     CAT_PHONE, 900,
     "骁龙 7+ Gen2，6.67 寸 120Hz，256G。中端里性能很能打，"
     "王者荣耀高帧率无压力。电池健康 95%，几乎全新。", 22),

    ("一加 Ace 2 256G 冰河蓝",
     CAT_PHONE, 1600,
     "骁龙 8+ Gen1，6.74 寸 120Hz，256G。性能释放不错，"
     "打游戏不发烫。电池健康 91%，无拆修，带原装 100W 充电器。", 11),

    ("OPPO Find X6 256G 大漠银月",
     CAT_PHONE, 2900,
     "天玑 9200，6.74 寸，256G。长焦拍照是强项，"
     "日常和游戏都够用。电池健康 88%，屏幕无划痕。", 16),

    ("vivo X90 256G 华夏红",
     CAT_PHONE, 2500,
     "天玑 9200，6.78 寸曲面屏，256G。蔡司影像，"
     "电池健康 90%。机身有轻微使用痕迹，功能全部正常。", 20),

    # ==================== 笔记本（18 条） ====================
    # ---------- 游戏本：独显 ----------
    ("联想拯救者 Y9000P 2023 款",
     CAT_LAPTOP, 5200,
     "i7-13700H + RTX 4060 8G 独显，16G 内存，1T 固态，16 寸 2.5K 165Hz。"
     "3A 大作高画质能跑，英雄联盟、CS2 这类更是随便打。"
     "电池健康良好，键盘无打油。带原装 300W 电源。", 6),

    ("联想拯救者 R7000P 2021 款",
     CAT_LAPTOP, 3200,
     "R7-5800H + RTX 3050Ti 4G 独显，16G 内存，512G 固态，15.6 寸 165Hz。"
     "主流网游全高画质没问题，绝地求生中高画质流畅。"
     "机身有正常使用痕迹，散热良好。", 13),

    ("华硕天选 4 游戏本",
     CAT_LAPTOP, 4600,
     "i7-12700H + RTX 4060 8G 独显，16G 内存，512G 固态，15.6 寸 144Hz。"
     "性能释放强，2K 分辨率下大部分游戏能跑高画质。"
     "带原装电源，电池健康 90%。", 8),

    ("戴尔 G15 5520 游戏本",
     CAT_LAPTOP, 3800,
     "i5-12500H + RTX 3050 4G 独显，16G 内存，512G 固态，15.6 寸 120Hz。"
     "入门游戏本，英雄联盟、原神、绝地求生都能跑。"
     "外观有轻微划痕，功能正常。", 17),

    ("惠普暗影精灵 8 游戏本",
     CAT_LAPTOP, 3500,
     "i5-11400H + RTX 3050 4G 独显，16G 内存，512G 固态，16.1 寸 144Hz。"
     "打英雄联盟和 CS2 完全够用。键盘背光正常，"
     "电池健康 85%。带原装电源。", 21),

    ("机械革命蛟龙 16 游戏本",
     CAT_LAPTOP, 4000,
     "R7-6800H + RTX 3060 6G 独显，16G 内存，512G 固态，16 寸 165Hz。"
     "性价比很高的游戏本，3A 中高画质能玩。"
     "风扇有点声音但散热正常。", 25),

    ("神舟战神 Z8 游戏本",
     CAT_LAPTOP, 3400,
     "i5-12400 + RTX 3050 4G 独显，16G 内存，512G 固态，15.6 寸 144Hz。"
     "桌面级 CPU，性能强。打游戏没问题，就是机身比较厚重。"
     "带原装电源。", 28),

    # ---------- 轻薄本：核显 ----------
    ("联想小新 Pro14 2023 款",
     CAT_LAPTOP, 3200,
     "i5-13500H 核显，16G 内存，1T 固态，14 寸 2.8K 120Hz。"
     "办公、看视频、轻度游戏（英雄联盟中画质）够用。"
     "重量 1.46kg，便携性好。电池健康 95%。", 10),

    ("联想小新 Air15 2021 款",
     CAT_LAPTOP, 1900,
     "i5-1135G7 核显，16G 内存，512G 固态，15.6 寸 1080P。"
     "日常办公和网课够用，英雄联盟低中画质能跑。"
     "键盘有轻微打油，功能正常。", 19),

    ("华为 MateBook 14 2021 款",
     CAT_LAPTOP, 2600,
     "i5-1135G7 核显，16G 内存，512G 固态，14 寸 2K 触控屏。"
     "屏幕素质好，适合办公和设计。游戏只能跑英雄联盟这类轻量级。"
     "带原装 65W 充电器。", 14),

    ("华为 MateBook D15 锐龙版",
     CAT_LAPTOP, 2200,
     "R5-5500U 核显，16G 内存，512G 固态，15.6 寸 1080P。"
     "办公本定位，英雄联盟中低画质可玩，3A 就别想了。"
     "机身有轻微使用痕迹。", 23),

    ("小米 RedmiBook Pro 15 2022",
     CAT_LAPTOP, 2800,
     "i5-12500H 核显，16G 内存，512G 固态，15.6 寸 3.2K 90Hz。"
     "屏幕分辨率高，适合看文档和剪简单视频。"
     "游戏性能一般，英雄联盟可以。", 26),

    ("华硕无畏 Pro15 锐龙版",
     CAT_LAPTOP, 3000,
     "R7-6800H 核显（Radeon 680M），16G 内存，512G 固态，15.6 寸 2.8K OLED。"
     "680M 核显性能接近入门独显，英雄联盟高画质、原神中画质能跑。"
     "OLED 屏幕色彩好。", 12),

    ("戴尔 XPS 13 9305",
     CAT_LAPTOP, 3300,
     "i7-1165G7 核显，16G 内存，512G 固态，13.3 寸 1080P。"
     "做工精致，重量只有 1.2kg，适合经常出差。"
     "游戏性能弱，只能跑英雄联盟这类。", 24),

    ("ThinkPad X1 Carbon 2021",
     CAT_LAPTOP, 3500,
     "i7-1165G7 核显，16G 内存，512G 固态，14 寸 1080P。"
     "键盘手感一流，商务办公首选。重量 1.13kg。"
     "游戏只能轻度，英雄联盟可以。", 27),

    ("ThinkPad T14 锐龙版",
     CAT_LAPTOP, 2400,
     "R5-5600U 核显，16G 内存，512G 固态，14 寸 1080P。"
     "稳定耐用，适合办公和编程。英雄联盟中低画质能跑。"
     "带原装 65W 充电器。", 29),

    # ---------- Mac ----------
    ("MacBook Pro 14 M2 Pro",
     CAT_LAPTOP, 8500,
     "M2 Pro 芯片（10 核 CPU / 16 核 GPU），16G 统一内存，512G 固态，14 寸 Liquid 视网膜 XDR。"
     "剪辑和开发都很强。游戏方面 Mac 生态有限，但英雄联盟有原生版本能跑。"
     "电池循环 80 次，健康 97%。", 9),

    ("MacBook Air M2 8+256",
     CAT_LAPTOP, 5200,
     "M2 芯片（8 核 CPU / 8 核 GPU），8G 统一内存，256G 固态，13.6 寸。"
     "轻薄静音无风扇，办公和轻度创作够用。"
     "游戏不是它的强项，英雄联盟可以跑。电池健康 94%。", 15),
]


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def main() -> None:
    if not PHOTOS.is_file():
        raise SystemExit(f"找不到 {PHOTOS}，先跑 seed_photos.py")
    keys = [r["objectKey"] for r in json.loads(PHOTOS.read_text(encoding="utf-8"))]
    if not keys:
        raise SystemExit("照片清单是空的")

    lines = [
        "-- 自动生成，勿手改：scripts/seed_phones_pcs.py",
        f"-- {len(ITEMS)} 条手机/笔记本，seller_id={SELLER_ID}（testuser）",
        "SET NAMES utf8mb4;",
        "USE market;",
        "",
    ]

    for i, (title, cat, price, desc, days) in enumerate(ITEMS):
        key = keys[i % len(keys)]
        lines.append(
            "INSERT INTO item "
            "(seller_id, title, description, category_id, price, status, cover_url, "
            " version, create_time, update_time) VALUES ("
            f"{SELLER_ID}, '{esc(title)}', '{esc(desc)}', {cat}, {price:.2f}, "
            f"'ON_SALE', '{esc(key)}', 0, "
            f"DATE_SUB(NOW(), INTERVAL {days} DAY), DATE_SUB(NOW(), INTERVAL {days} DAY));"
        )
        lines.append(
            "INSERT INTO item_image (item_id, url, sort) VALUES "
            f"(LAST_INSERT_ID(), '{esc(key)}', 0);"
        )
        lines.append("")

    OUT_SQL.write_text("\n".join(lines), encoding="utf-8")
    phones = sum(1 for x in ITEMS if x[1] == CAT_PHONE)
    laptops = sum(1 for x in ITEMS if x[1] == CAT_LAPTOP)
    print(f"写了 {len(ITEMS)} 条：手机 {phones} + 笔记本 {laptops}")
    print(f"价格区间：{min(x[2] for x in ITEMS):.0f} ~ {max(x[2] for x in ITEMS):.0f} 元")
    print(f"输出：{OUT_SQL}")


if __name__ == "__main__":
    main()
