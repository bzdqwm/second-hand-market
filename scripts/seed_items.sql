-- 自动生成，勿手改：scripts/seed_items.py
-- 30 条演示商品，seller_id=2（testuser）
SET NAMES utf8mb4;
USE market;

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPhone 13 128G 星光色', '自用一年半，电池健康 89%，无拆无修，屏幕无划痕。国行双卡，带原装充电线和包装盒。因为换了 15 所以出。', 2, 2800.00, 'ON_SALE', 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0, DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(NOW(), INTERVAL 3 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '红米 K60 256G 墨羽', '骁龙 8+ Gen1，12G+256G，2K 直屏 120Hz。边框有轻微使用痕迹，屏幕完好无磕碰。附赠原装 67W 充电器。', 2, 1350.00, 'ON_SALE', 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0, DATE_SUB(NOW(), INTERVAL 6 DAY), DATE_SUB(NOW(), INTERVAL 6 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPad Air 4 64G WiFi 天蓝色', '2021 款，A14 芯片，10.9 寸全面屏。电池健康 91%，一直贴膜带壳使用，机身无磕碰。附赠第三方保护壳。', 3, 2350.00, 'ON_SALE', 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0, DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'iPad mini 6 256G 星光色', '2022 年买的，A15 芯片，8.3 寸。用得不多，几乎全新，电池循环 60 次左右。原装充电头和数据线都在。', 3, 3200.00, 'ON_SALE', 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0, DATE_SUB(NOW(), INTERVAL 9 DAY), DATE_SUB(NOW(), INTERVAL 9 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '华为 MatePad 11 6+128', '骁龙 865，11 寸 120Hz 高刷屏，支持 M-Pencil（笔另算）。屏幕有一处极细划痕，贴膜后看不出来。', 3, 1420.00, 'ON_SALE', 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0, DATE_SUB(NOW(), INTERVAL 15 DAY), DATE_SUB(NOW(), INTERVAL 15 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '联想小新 Air14 锐龙版', 'R5-5500U，16G 内存，512G 固态，14 寸 1080P。大学用了两年，键盘无打油，电池还能撑 4 小时左右。带原装电源。', 4, 2100.00, 'ON_SALE', 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0, DATE_SUB(NOW(), INTERVAL 4 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'MacBook Air M1 8+256 深空灰', '2020 款 M1，电池循环 120 次，健康度 93%。无维修无进液，屏幕完美。因为要跑大型软件换 Pro 了。', 4, 4200.00, 'ON_SALE', 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0, DATE_SUB(NOW(), INTERVAL 8 DAY), DATE_SUB(NOW(), INTERVAL 8 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'ThinkPad T480 i5-8250U', '办公神机，i5-8250U 16G 512G。经典键盘手感，屏幕 1080P 有轻微亮斑（右下角，不影响使用）。双电池设计。', 4, 1650.00, 'ON_SALE', 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0, DATE_SUB(NOW(), INTERVAL 18 DAY), DATE_SUB(NOW(), INTERVAL 18 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '索尼 A6000 微单套机 16-50', '快门数约 8000，成色九成新。16-50mm 套头，无霉无雾。附赠 64G 卡和备用电池一块。适合入门。', 5, 2400.00, 'ON_SALE', 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0, DATE_SUB(NOW(), INTERVAL 12 DAY), DATE_SUB(NOW(), INTERVAL 12 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'AirPods Pro 2 国行', '主动降噪，H2 芯片，续航很好。左右耳和充电盒都正常，已过保。附赠替换耳塞三副。', 6, 950.00, 'ON_SALE', 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0, DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(NOW(), INTERVAL 5 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '索尼 WH-1000XM4 头戴降噪', '降噪效果一流，适合通勤和自习。耳罩无脱皮，头梁有轻微压痕。带原装收纳盒和音频线。', 6, 1100.00, 'ON_SALE', 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0, DATE_SUB(NOW(), INTERVAL 14 DAY), DATE_SUB(NOW(), INTERVAL 14 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '漫步者 R1700BT 蓝牙音箱', '桌面 2.0 音箱，蓝牙 5.0，木质箱体。声音偏暖，听人声很舒服。搬家带不走，自提优先。', 6, 380.00, 'ON_SALE', 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0, DATE_SUB(NOW(), INTERVAL 25 DAY), DATE_SUB(NOW(), INTERVAL 25 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '罗技 MX Keys 无线键盘', '全尺寸背光键盘，蓝牙+USB 双模，可连三台设备。键程舒服，打字很静。掌托有轻微使用痕迹。', 1, 420.00, 'ON_SALE', 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0, DATE_SUB(NOW(), INTERVAL 7 DAY), DATE_SUB(NOW(), INTERVAL 7 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '罗技 G502 HERO 鼠标', '有线游戏鼠标，HERO 25K 传感器，11 个可编程按键。配重块齐全，线材完好。', 1, 180.00, 'ON_SALE', 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0, DATE_SUB(NOW(), INTERVAL 16 DAY), DATE_SUB(NOW(), INTERVAL 16 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '戴尔 U2419H 24寸显示器', '24 寸 1080P IPS，99% sRGB，出厂校色。支持升降旋转，接口 HDMI+DP。无坏点无亮点。', 1, 620.00, 'ON_SALE', 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0, DATE_SUB(NOW(), INTERVAL 10 DAY), DATE_SUB(NOW(), INTERVAL 10 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '任天堂 Switch OLED 白色', '2023 年买的 OLED 版，屏幕完好，Joy-Con 无漂移。附赠《塞尔达：王国之泪》和《马力欧赛车 8》两张卡带。', 1, 1650.00, 'ON_SALE', 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0, DATE_SUB(NOW(), INTERVAL 13 DAY), DATE_SUB(NOW(), INTERVAL 13 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '宜家 LINNMON 书桌 120x60', '白色桌面 + 黑色桌腿，120x60cm。用了两年，桌面有一小块水渍痕迹。太重了只能自提，地址在城东。', 11, 200.00, 'ON_SALE', 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0, DATE_SUB(NOW(), INTERVAL 20 DAY), DATE_SUB(NOW(), INTERVAL 20 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '人体工学椅 网面 带腰托', '网面透气，可调腰托和扶手，靠背能后仰锁定。气压杆正常无异响。因为换了大班椅出掉。', 11, 450.00, 'ON_SALE', 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0, DATE_SUB(NOW(), INTERVAL 17 DAY), DATE_SUB(NOW(), INTERVAL 17 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '苏泊尔电饭煲 4L', '4L 容量，3~5 人够用。不粘内胆，无涂层脱落。附赠蒸笼和量杯。功能全部正常。', 12, 130.00, 'ON_SALE', 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0, DATE_SUB(NOW(), INTERVAL 22 DAY), DATE_SUB(NOW(), INTERVAL 22 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '美的空气炸锅 5L', '2023 款 5L 大容量，机械旋钮，操作简单。内胆可拆洗，无油污残留。用过不到 20 次。', 12, 160.00, 'ON_SALE', 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0, DATE_SUB(NOW(), INTERVAL 19 DAY), DATE_SUB(NOW(), INTERVAL 19 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '戴森 V8 无绳吸尘器', '电池去年刚换新，续航正常。吸头配件齐全（地板刷、缝隙刷、床褥刷）。机身有正常使用划痕。', 13, 1200.00, 'ON_SALE', 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0, DATE_SUB(NOW(), INTERVAL 24 DAY), DATE_SUB(NOW(), INTERVAL 24 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/9583a88c74734e61993e7ae3197f0353.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '小米米家台灯 Pro', '国AA 级照度，无频闪，支持 App 调光调色温。灯臂可折叠。用了一年多，功能正常。', 13, 90.00, 'ON_SALE', 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0, DATE_SUB(NOW(), INTERVAL 26 DAY), DATE_SUB(NOW(), INTERVAL 26 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/b39a68c845004af8a008954ba84d4753.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '优衣库摇粒绒外套 L 码 黑色', '男款 L 码，黑色，穿过一冬天。无起球无破损，拉链顺滑。因为买大了出掉。', 21, 80.00, 'ON_SALE', 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0, DATE_SUB(NOW(), INTERVAL 23 DAY), DATE_SUB(NOW(), INTERVAL 23 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/609852f347884b5daaf1e3450b499f43.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, 'Nike Air Force 1 42 码 白色', '经典全白 AF1，42 码。九成新，鞋底磨损很轻，鞋面已清洁过。附赠原鞋盒。', 22, 320.00, 'ON_SALE', 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0, DATE_SUB(NOW(), INTERVAL 27 DAY), DATE_SUB(NOW(), INTERVAL 27 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/67032774b10a4e9295f4e9dec94265be.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '阿迪达斯 Ultraboost 41 码', 'Boost 中底，跑步穿很软弹。41 码，跑量约 200 公里。鞋面完好，鞋底正常磨损。', 22, 280.00, 'ON_SALE', 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0, DATE_SUB(NOW(), INTERVAL 29 DAY), DATE_SUB(NOW(), INTERVAL 29 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/4388dc7185c747ec9c78f2ac6a11ba54.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '考研数学复习全书 2024 版', '李永乐 2024 版数学一，数一数二通用。做过前两章，后面全新，无笔记无划线。', 31, 45.00, 'ON_SALE', 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_SUB(NOW(), INTERVAL 30 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/6dc388bb91bd4a4390448323a20c0c30.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '计算机网络 第8版 谢希仁', '经典教材，第 8 版。翻阅过，无笔记，书角有轻微卷边。考研和上课都用得上。', 31, 30.00, 'ON_SALE', 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_SUB(NOW(), INTERVAL 30 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/ce9f519808454fe4b348dda81070c540.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '三体全集 三册 重庆出版社', '刘慈欣三体三部曲，重庆出版社版本。三本都在，九成新，无笔记。适合收藏或送人。', 32, 55.00, 'ON_SALE', 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_SUB(NOW(), INTERVAL 30 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/a886d8e1824a4b0c998493d416a94114.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '可拆卸哑铃 20kg 一对', '包胶哑铃，单只 10kg，可拆成 2.5/5/10 组合。包胶无破损。太重只能自提。', 41, 150.00, 'ON_SALE', 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_SUB(NOW(), INTERVAL 30 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/52aa0409df0b48c6befc55aec4c4ac3a.jpg', 0);

INSERT INTO item (seller_id, title, description, category_id, price, status, cover_url,  version, create_time, update_time) VALUES (2, '斯伯丁 7 号篮球', '室内外通用 PU 材质，7 号标准球。打了半年，弹性正常，表面有正常磨损，不漏气。', 42, 85.00, 'ON_SALE', 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_SUB(NOW(), INTERVAL 30 DAY));
INSERT INTO item_image (item_id, url, sort) VALUES (LAST_INSERT_ID(), 'items/2026/12/22/199457843d4d41fb90d4b64ea4a943e1.jpg', 0);

-- 共 30 条