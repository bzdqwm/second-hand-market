-- 自动生成，勿手改：scripts/seed_phones_pcs.py
-- 30 条手机/笔记本，seller_id=2（testuser）
SET NAMES utf8mb4;
USE market;

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPhone 15 128G 蓝色', 'A16 芯片，6.1 寸灵动岛屏，128G。用了一年，电池健康 88%，无拆无修无进水，边框有一处很细的划痕（照片里能看出来）。带原装充电线和包装盒。', 2, 4500.00, 'ON_SALE', 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0, DATE_SUB(NOW(), INTERVAL 4 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPhone 14 Pro 256G 暗紫色', 'A16 芯片，120Hz 自适应刷新率，256G。电池健康 85%，一直贴膜带壳，屏幕完好。因为换了 15 Pro 出掉。', 2, 4200.00, 'ON_SALE', 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0, DATE_SUB(NOW(), INTERVAL 7 DAY), DATE_SUB(NOW(), INTERVAL 7 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPhone 12 64G 白色', 'A14 芯片，6.1 寸，64G。电池健康 79%（该换了，介意勿拍），屏幕无划痕，后盖有轻微使用痕迹。单机，无配件。', 2, 1800.00, 'ON_SALE', 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0, DATE_SUB(NOW(), INTERVAL 12 DAY), DATE_SUB(NOW(), INTERVAL 12 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPhone SE 3 64G 黑色', 'A15 芯片，4.7 寸小屏，64G。性能强但屏幕小，适合当备用机或给长辈。电池健康 90%，无维修。带原装充电头。', 2, 1500.00, 'ON_SALE', 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0, DATE_SUB(NOW(), INTERVAL 18 DAY), DATE_SUB(NOW(), INTERVAL 18 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华为 Mate 60 Pro 256G 雅丹黑', '麒麟 9000S，6.82 寸四曲屏，256G。卫星通话功能正常，电池健康 92%，无拆修。带原装充电器和数据线。', 2, 4800.00, 'ON_SALE', 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0, DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(NOW(), INTERVAL 5 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华为 P60 128G 洛可可白', '骁龙 8+ Gen1（4G），6.67 寸，128G。拍照能力强，电池健康 87%。屏幕边缘有一处细微磕痕，不影响显示。', 2, 2800.00, 'ON_SALE', 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0, DATE_SUB(NOW(), INTERVAL 15 DAY), DATE_SUB(NOW(), INTERVAL 15 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '小米 14 256G 黑色', '骁龙 8 Gen3，6.36 寸小屏旗舰，120Hz，256G。性能很强，打原神全高画质稳定。电池健康 94%，无维修记录。', 2, 3200.00, 'ON_SALE', 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0, DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(NOW(), INTERVAL 3 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '小米 13 128G 白色', '骁龙 8 Gen2，6.36 寸，128G。日常使用很流畅，电池健康 89%。屏幕完好，边框有轻微磨损。带原装 67W 充电器。', 2, 2300.00, 'ON_SALE', 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0, DATE_SUB(NOW(), INTERVAL 9 DAY), DATE_SUB(NOW(), INTERVAL 9 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '红米 Note 12 Turbo 256G', '骁龙 7+ Gen2，6.67 寸 120Hz，256G。中端里性能很能打，王者荣耀高帧率无压力。电池健康 95%，几乎全新。', 2, 900.00, 'ON_SALE', 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0, DATE_SUB(NOW(), INTERVAL 22 DAY), DATE_SUB(NOW(), INTERVAL 22 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '一加 Ace 2 256G 冰河蓝', '骁龙 8+ Gen1，6.74 寸 120Hz，256G。性能释放不错，打游戏不发烫。电池健康 91%，无拆修，带原装 100W 充电器。', 2, 1600.00, 'ON_SALE', 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0, DATE_SUB(NOW(), INTERVAL 11 DAY), DATE_SUB(NOW(), INTERVAL 11 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'OPPO Find X6 256G 大漠银月', '天玑 9200，6.74 寸，256G。长焦拍照是强项，日常和游戏都够用。电池健康 88%，屏幕无划痕。', 2, 2900.00, 'ON_SALE', 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0, DATE_SUB(NOW(), INTERVAL 16 DAY), DATE_SUB(NOW(), INTERVAL 16 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'vivo X90 256G 华夏红', '天玑 9200，6.78 寸曲面屏，256G。蔡司影像，电池健康 90%。机身有轻微使用痕迹，功能全部正常。', 2, 2500.00, 'ON_SALE', 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0, DATE_SUB(NOW(), INTERVAL 20 DAY), DATE_SUB(NOW(), INTERVAL 20 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '联想拯救者 Y9000P 2023 款', 'i7-13700H + RTX 4060 8G 独显，16G 内存，1T 固态，16 寸 2.5K 165Hz。3A 大作高画质能跑，英雄联盟、CS2 这类更是随便打。电池健康良好，键盘无打油。带原装 300W 电源。', 4, 5200.00, 'ON_SALE', 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0, DATE_SUB(NOW(), INTERVAL 6 DAY), DATE_SUB(NOW(), INTERVAL 6 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '联想拯救者 R7000P 2021 款', 'R7-5800H + RTX 3050Ti 4G 独显，16G 内存，512G 固态，15.6 寸 165Hz。主流网游全高画质没问题，绝地求生中高画质流畅。机身有正常使用痕迹，散热良好。', 4, 3200.00, 'ON_SALE', 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0, DATE_SUB(NOW(), INTERVAL 13 DAY), DATE_SUB(NOW(), INTERVAL 13 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华硕天选 4 游戏本', 'i7-12700H + RTX 4060 8G 独显，16G 内存，512G 固态，15.6 寸 144Hz。性能释放强，2K 分辨率下大部分游戏能跑高画质。带原装电源，电池健康 90%。', 4, 4600.00, 'ON_SALE', 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0, DATE_SUB(NOW(), INTERVAL 8 DAY), DATE_SUB(NOW(), INTERVAL 8 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '戴尔 G15 5520 游戏本', 'i5-12500H + RTX 3050 4G 独显，16G 内存，512G 固态，15.6 寸 120Hz。入门游戏本，英雄联盟、原神、绝地求生都能跑。外观有轻微划痕，功能正常。', 4, 3800.00, 'ON_SALE', 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0, DATE_SUB(NOW(), INTERVAL 17 DAY), DATE_SUB(NOW(), INTERVAL 17 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '惠普暗影精灵 8 游戏本', 'i5-11400H + RTX 3050 4G 独显，16G 内存，512G 固态，16.1 寸 144Hz。打英雄联盟和 CS2 完全够用。键盘背光正常，电池健康 85%。带原装电源。', 4, 3500.00, 'ON_SALE', 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0, DATE_SUB(NOW(), INTERVAL 21 DAY), DATE_SUB(NOW(), INTERVAL 21 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '机械革命蛟龙 16 游戏本', 'R7-6800H + RTX 3060 6G 独显，16G 内存，512G 固态，16 寸 165Hz。性价比很高的游戏本，3A 中高画质能玩。风扇有点声音但散热正常。', 4, 4000.00, 'ON_SALE', 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0, DATE_SUB(NOW(), INTERVAL 25 DAY), DATE_SUB(NOW(), INTERVAL 25 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '神舟战神 Z8 游戏本', 'i5-12400 + RTX 3050 4G 独显，16G 内存，512G 固态，15.6 寸 144Hz。桌面级 CPU，性能强。打游戏没问题，就是机身比较厚重。带原装电源。', 4, 3400.00, 'ON_SALE', 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0, DATE_SUB(NOW(), INTERVAL 28 DAY), DATE_SUB(NOW(), INTERVAL 28 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '联想小新 Pro14 2023 款', 'i5-13500H 核显，16G 内存，1T 固态，14 寸 2.8K 120Hz。办公、看视频、轻度游戏（英雄联盟中画质）够用。重量 1.46kg，便携性好。电池健康 95%。', 4, 3200.00, 'ON_SALE', 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0, DATE_SUB(NOW(), INTERVAL 10 DAY), DATE_SUB(NOW(), INTERVAL 10 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '联想小新 Air15 2021 款', 'i5-1135G7 核显，16G 内存，512G 固态，15.6 寸 1080P。日常办公和网课够用，英雄联盟低中画质能跑。键盘有轻微打油，功能正常。', 4, 1900.00, 'ON_SALE', 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0, DATE_SUB(NOW(), INTERVAL 19 DAY), DATE_SUB(NOW(), INTERVAL 19 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华为 MateBook 14 2021 款', 'i5-1135G7 核显，16G 内存，512G 固态，14 寸 2K 触控屏。屏幕素质好，适合办公和设计。游戏只能跑英雄联盟这类轻量级。带原装 65W 充电器。', 4, 2600.00, 'ON_SALE', 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0, DATE_SUB(NOW(), INTERVAL 14 DAY), DATE_SUB(NOW(), INTERVAL 14 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华为 MateBook D15 锐龙版', 'R5-5500U 核显，16G 内存，512G 固态，15.6 寸 1080P。办公本定位，英雄联盟中低画质可玩，3A 就别想了。机身有轻微使用痕迹。', 4, 2200.00, 'ON_SALE', 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0, DATE_SUB(NOW(), INTERVAL 23 DAY), DATE_SUB(NOW(), INTERVAL 23 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '小米 RedmiBook Pro 15 2022', 'i5-12500H 核显，16G 内存，512G 固态，15.6 寸 3.2K 90Hz。屏幕分辨率高，适合看文档和剪简单视频。游戏性能一般，英雄联盟可以。', 4, 2800.00, 'ON_SALE', 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0, DATE_SUB(NOW(), INTERVAL 26 DAY), DATE_SUB(NOW(), INTERVAL 26 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华硕无畏 Pro15 锐龙版', 'R7-6800H 核显（Radeon 680M），16G 内存，512G 固态，15.6 寸 2.8K OLED。680M 核显性能接近入门独显，英雄联盟高画质、原神中画质能跑。OLED 屏幕色彩好。', 4, 3000.00, 'ON_SALE', 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0, DATE_SUB(NOW(), INTERVAL 12 DAY), DATE_SUB(NOW(), INTERVAL 12 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '戴尔 XPS 13 9305', 'i7-1165G7 核显，16G 内存，512G 固态，13.3 寸 1080P。做工精致，重量只有 1.2kg，适合经常出差。游戏性能弱，只能跑英雄联盟这类。', 4, 3300.00, 'ON_SALE', 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0, DATE_SUB(NOW(), INTERVAL 24 DAY), DATE_SUB(NOW(), INTERVAL 24 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'ThinkPad X1 Carbon 2021', 'i7-1165G7 核显，16G 内存，512G 固态，14 寸 1080P。键盘手感一流，商务办公首选。重量 1.13kg。游戏只能轻度，英雄联盟可以。', 4, 3500.00, 'ON_SALE', 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0, DATE_SUB(NOW(), INTERVAL 27 DAY), DATE_SUB(NOW(), INTERVAL 27 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'ThinkPad T14 锐龙版', 'R5-5600U 核显，16G 内存，512G 固态，14 寸 1080P。稳定耐用，适合办公和编程。英雄联盟中低画质能跑。带原装 65W 充电器。', 4, 2400.00, 'ON_SALE', 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0, DATE_SUB(NOW(), INTERVAL 29 DAY), DATE_SUB(NOW(), INTERVAL 29 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'MacBook Pro 14 M2 Pro', 'M2 Pro 芯片（10 核 CPU / 16 核 GPU），16G 统一内存，512G 固态，14 寸 Liquid 视网膜 XDR。剪辑和开发都很强。游戏方面 Mac 生态有限，但英雄联盟有原生版本能跑。电池循环 80 次，健康 97%。', 4, 8500.00, 'ON_SALE', 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0, DATE_SUB(NOW(), INTERVAL 9 DAY), DATE_SUB(NOW(), INTERVAL 9 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'MacBook Air M2 8+256', 'M2 芯片（8 核 CPU / 8 核 GPU），8G 统一内存，256G 固态，13.6 寸。轻薄静音无风扇，办公和轻度创作够用。游戏不是它的强项，英雄联盟可以跑。电池健康 94%。', 4, 5200.00, 'ON_SALE', 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0, DATE_SUB(NOW(), INTERVAL 15 DAY), DATE_SUB(NOW(), INTERVAL 15 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0);
