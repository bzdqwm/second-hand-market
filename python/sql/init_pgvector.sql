-- ============================================================
-- Step 10：向量表初始化（PostgreSQL + pgvector）
--
-- 执行方式（宿主机）：
--   docker exec -i market-postgres psql -U market -d market < init_pgvector.sql
--
-- 这两张表不在 MySQL，理由是 MySQL 没有向量索引，
-- 余弦距离（<=>）和 HNSW 索引只有 pgvector 提供。
--
-- ⚠️ 维度 1024 一旦灌了数据就不能改。
--    换 embedding 模型（维度变了）必须：建新表 → 重灌 → 切过去。
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- ------------------------------------------------------------
-- item_vec：商品向量
--   找货 / 智能估价 / 智能问答 的检索源
--
-- 为什么价格和状态也冗余在这里：
--   Python 不碰 MySQL 业务库（规格表定的），而参考价要按价格统计。
--   索引商品时 Java 把 price/status 一起推过来，检索完就能直接算分位数，
--   不用再回查 MySQL。代价是商品改价后要重灌这条索引才会更新。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS item_vec (
    item_id     BIGINT        PRIMARY KEY,          -- 对应 MySQL item.id
    content     TEXT          NOT NULL,             -- 拼起来送去 embedding 的原文，便于排查
    embedding   VECTOR(1024)  NOT NULL,             -- bge-m3 输出，1024 维
    price       NUMERIC(10,2),                      -- 标价（Step 15 参考价用）
    status      VARCHAR(20),                        -- 商品状态 ON_SALE/SOLD…（Step 15 三级兜底用）
    category_id BIGINT,                             -- 类目 ID，参考价按类目收窄
    update_time TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- 老库补列（Step 15 新增）。ADD COLUMN IF NOT EXISTS 保证脚本可重复执行。
ALTER TABLE item_vec ADD COLUMN IF NOT EXISTS price       NUMERIC(10,2);
ALTER TABLE item_vec ADD COLUMN IF NOT EXISTS status      VARCHAR(20);
ALTER TABLE item_vec ADD COLUMN IF NOT EXISTS category_id BIGINT;

COMMENT ON TABLE  item_vec           IS '商品语义向量，来源 MySQL item.title + description';
COMMENT ON COLUMN item_vec.content   IS 'embedding 的输入原文，重灌时不用回查 MySQL';
COMMENT ON COLUMN item_vec.embedding IS 'bge-m3 向量，1024 维';
COMMENT ON COLUMN item_vec.price     IS '标价冗余：Python 不连 MySQL，参考价要靠它统计';
COMMENT ON COLUMN item_vec.status    IS '状态冗余：三级兜底先取 SOLD 再取 ON_SALE';

-- HNSW 索引：近似最近邻搜索
--   m                每个节点的最大连接数，越大越准越占内存（16 是常用默认）
--   ef_construction  建索引时的候选集大小，越大越准、建得越慢
--   vector_cosine_ops 距离算子族，对应查询里的 <=>（余弦距离）
-- 没有这个索引，每次检索都是全表扫描 + 逐行算距离
CREATE INDEX IF NOT EXISTS idx_item_vec_embedding
    ON item_vec USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- 参考价按类目过滤时要走索引，不然每次都是全表扫
CREATE INDEX IF NOT EXISTS idx_item_vec_category
    ON item_vec (category_id);

-- ------------------------------------------------------------
-- rule：审核规则主表（Step 13）
--   全文原样存，一个字都不切；一条规则 = 一行
--   向量在 rule_vec 里，靠 rule_id 关联
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rule (
    rule_id       VARCHAR(64)  PRIMARY KEY,
    title         TEXT         NOT NULL,              -- 规则名，如「管制刀具」
    category      VARCHAR(64)  NOT NULL,              -- 规则大类（粗分类）
    category_name TEXT,                               -- 大类全称，用于前端展示
    level         VARCHAR(16)  NOT NULL DEFAULT 'FORBIDDEN',  -- FORBIDDEN 禁售 / RESTRICTED 限售
    condition     TEXT         NOT NULL,              -- 判定条件：什么算违规
    examples      JSONB        NOT NULL DEFAULT '[]', -- 典型表述（真实口吻），用于展示与向量化
    exempt        TEXT,                               -- 豁免情形：命中后仍可放行的例外
    action        TEXT,                               -- 处置动作
    source        TEXT,                               -- 出处，审核理由要能指向依据
    rule_ver      VARCHAR(20)  NOT NULL DEFAULT 'v1',
    update_time   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

COMMENT ON TABLE  rule           IS '审核规则主表，全文不切分，Step 13 灌入';
COMMENT ON COLUMN rule.exempt    IS '豁免情形，只进 prompt，不参与向量计算';
COMMENT ON COLUMN rule.rule_ver  IS '规则库版本，审核记录回溯用';

-- ------------------------------------------------------------
-- rule_vec：审核规则向量 + 关键词索引（双路召回）
--   一行 = 一条规则，只存 rule_id + 向量 + 分词文本，正文在 rule 表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rule_vec (
    rule_id     VARCHAR(64)   PRIMARY KEY,          -- 外键 -> rule.rule_id
    title       TEXT          NOT NULL,             -- 冗余一份标题，方便排查
    content     TEXT          NOT NULL,             -- 送 embedding 的原文（embed_text）
    embedding   VECTOR(1024)  NOT NULL,
    kw_text     TEXT          NOT NULL DEFAULT '',  -- jieba 分词后空格拼接，供 tsvector 用
    tsv         TSVECTOR,                           -- 关键词路召回用
    category    VARCHAR(64),
    level       VARCHAR(16),
    rule_ver    VARCHAR(20)   NOT NULL DEFAULT 'v1',-- 规则库版本，对应 audit_record.rule_ver
    update_time TIMESTAMPTZ   NOT NULL DEFAULT now()
);

COMMENT ON TABLE  rule_vec        IS '审核规则语义向量 + 关键词索引，Step 13 灌入';
COMMENT ON COLUMN rule_vec.kw_text IS 'jieba 分词结果，空格分隔；PG 的 simple 配置不做中文分词，必须自己先分好';
COMMENT ON COLUMN rule_vec.rule_ver IS '规则库版本，审核记录里回溯用的是哪一版规则';

-- Step 10 时 rule_vec 已经建过（只有 6 列），这里补 Step 13 要用的列。
-- 用 ADD COLUMN IF NOT EXISTS 保证脚本可重复执行（新库、老库都能跑）。
ALTER TABLE rule_vec ADD COLUMN IF NOT EXISTS kw_text  TEXT NOT NULL DEFAULT '';
ALTER TABLE rule_vec ADD COLUMN IF NOT EXISTS tsv      TSVECTOR;
ALTER TABLE rule_vec ADD COLUMN IF NOT EXISTS category VARCHAR(64);
ALTER TABLE rule_vec ADD COLUMN IF NOT EXISTS level    VARCHAR(16);

CREATE INDEX IF NOT EXISTS idx_rule_vec_embedding
    ON rule_vec USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- 关键词路：GIN 索引让 @@ 查询走倒排，而不是全表扫
CREATE INDEX IF NOT EXISTS idx_rule_vec_tsv
    ON rule_vec USING gin (tsv);