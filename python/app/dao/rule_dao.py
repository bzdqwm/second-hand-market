"""rule（规则主表）+ rule_vec（规则向量/关键词表）的读写。

两张表分工：
    rule      全文原样存，一个字都不切
    rule_vec  只存 rule_id + 向量 + 分词文本

检索时一条 SQL 就把「比向量」和「取原文」一起干了（JOIN），不用查两趟。
"""

import json

from app.core import db


async def upsert_rules(rows: list[tuple]) -> int:
    """批量写入规则主表（幂等）。

    rows 的每一项：
        (rule_id, title, category, category_name, level,
         condition, examples_json, exempt, action, source, rule_ver)
    """
    if not rows:
        return 0
    async with db.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.executemany(
                """
                INSERT INTO rule (rule_id, title, category, category_name, level,
                                  condition, examples, exempt, action, source, rule_ver, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, now())
                ON CONFLICT (rule_id) DO UPDATE
                   SET title         = EXCLUDED.title,
                       category      = EXCLUDED.category,
                       category_name = EXCLUDED.category_name,
                       level         = EXCLUDED.level,
                       condition     = EXCLUDED.condition,
                       examples      = EXCLUDED.examples,
                       exempt        = EXCLUDED.exempt,
                       action        = EXCLUDED.action,
                       source        = EXCLUDED.source,
                       rule_ver      = EXCLUDED.rule_ver,
                       update_time   = now()
                """,
                rows,
            )
    return len(rows)


async def upsert_vecs(rows: list[tuple]) -> int:
    """批量写入规则向量 + 关键词索引（幂等）。

    rows 的每一项：
        (rule_id, title, content, embedding, kw_text, title_kw, category, level, rule_ver)

    tsv 不传值，用 SQL 现算：标题用 A 权重、正文用 B 权重。
    为什么必须分开加权：用户写「毒 品」时，标题「毒品及毒品衍生品」命中的信号
    远比正文里随便出现「毒品」两个字强；不加权的话，长正文的规则会互相抢排名。
    PG 的 simple 配置不做中文分词，所以两段文本都要先在 Python 侧切好、空格分隔。
    """
    if not rows:
        return 0
    params = [
        (r[0], r[1], r[2], r[3], r[4], r[5], r[4], r[6], r[7], r[8])
        for r in rows
    ]
    async with db.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.executemany(
                """
                INSERT INTO rule_vec (rule_id, title, content, embedding, kw_text, tsv,
                                      category, level, rule_ver, update_time)
                VALUES (%s, %s, %s, %s, %s,
                        setweight(to_tsvector('simple', %s), 'A')
                        || setweight(to_tsvector('simple', %s), 'B'),
                        %s, %s, %s, now())
                ON CONFLICT (rule_id) DO UPDATE
                   SET title       = EXCLUDED.title,
                       content     = EXCLUDED.content,
                       embedding   = EXCLUDED.embedding,
                       kw_text     = EXCLUDED.kw_text,
                       tsv         = EXCLUDED.tsv,
                       category    = EXCLUDED.category,
                       level       = EXCLUDED.level,
                       rule_ver    = EXCLUDED.rule_ver,
                       update_time = now()
                """,
                params,
            )
    return len(rows)


async def search_vector(vector: list[float], k: int, min_sim: float) -> list[tuple]:
    """向量路召回：按余弦距离取最像的 k 条。

    返回每一项：(rule_id, distance, similarity)

    第一级阈值写在 SQL 的 WHERE 里（`距离 <= 1 - min_sim`），不是查回来再过滤。
    这个顺序很关键：
      - 先过滤再 LIMIT：拿到手的 k 条一定都合格，k 是真实条数；
      - 先 LIMIT 再过滤：可能取回 10 条、筛完只剩 6 条，白占了名额，
        后面第 11、12 条本来合格却没机会进来。
    而且写成 `embedding <=> q <= x` 才能让 HNSW 索引生效。
    """
    max_distance = 1 - min_sim
    async with db.pool.connection() as conn:
        cur = await conn.execute(
            """
            SELECT rule_id,
                   embedding <=> %s::vector        AS distance,
                   1 - (embedding <=> %s::vector)  AS similarity
            FROM rule_vec
            WHERE embedding <=> %s::vector <= %s
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (vector, vector, vector, max_distance, vector, k),
        )
        return await cur.fetchall()


async def search_keyword(kw_text: str, k: int) -> list[tuple]:
    """关键词路召回：按**命中词元个数**排序，取 k 条。

    返回每一项：(rule_id, cover, rank)

    为什么不用 ts_rank_cd（覆盖密度）：
        实测同一条规则的 example 查询，ts_rank_cd 的 @1 只有 0.82，
        ts_rank/cover 能到 0.98 —— 规则正文长短差不齐，密度分把长文档压得太狠，
        短文档靠「词少密度高」抢排名。命中词元个数才是公平的量。

    排序组合：cover DESC（覆盖度，与文档长度无关）→ ts_rank DESC（词频，破并列）。
    只用 cover 会有大量并列（短查询几个词就能全覆盖多条规则），必须带次排序键。

    两个关键点：
    1. 传进来的必须是「已分词 + 空格拼接」的文本，不能是原始中文句子；
    2. 用 to_tsquery 而不是 plainto_tsquery：
       后者把空格当成 AND，要求所有词元同时出现，中文分词后几乎必然落空；
       前者支持 `a | b | c`，等价于 OR，只要有命中就算召回。
    """
    terms = [t.replace("'", "") for t in (kw_text or "").split() if t.strip()]
    if not terms:
        return []

    ts_query = " | ".join(f"'{t}'" for t in terms)
    async with db.pool.connection() as conn:
        cur = await conn.execute(
            """
            SELECT s.rule_id, s.cover, s.rank
            FROM (
                SELECT rule_id,
                       (SELECT count(*) FROM unnest(%s::text[]) AS q(term)
                         WHERE tsv @@ to_tsquery('simple', quote_literal(q.term))) AS cover,
                       ts_rank(tsv, to_tsquery('simple', %s)) AS rank,
                       tsv
                FROM rule_vec
                WHERE tsv @@ to_tsquery('simple', %s)
            ) s
            ORDER BY s.cover DESC, s.rank DESC
            LIMIT %s
            """,
            (terms, ts_query, ts_query, k),
        )
        return await cur.fetchall()


async def fetch_rules(rule_ids: list[str]) -> dict[str, tuple]:
    """按 rule_id 批量取规则原文（含豁免）。

    返回 {rule_id: (title, category, level, condition, examples, exempt, action, source, rule_ver)}

    rule_ver 一起取：审核记录要落「这一判决用的是哪一版规则」，将来规则改了才能回溯。
    """
    if not rule_ids:
        return {}
    async with db.pool.connection() as conn:
        cur = await conn.execute(
            """
            SELECT rule_id, title, category, level, condition, examples,
                   exempt, action, source, rule_ver
            FROM rule
            WHERE rule_id = ANY(%s)
            """,
            (rule_ids,),
        )
        rows = await cur.fetchall()
    return {r[0]: r[1:] for r in rows}


def parse_examples(raw) -> list[str]:
    """examples 在 rule 表里是 JSONB，psycopg 取回来可能是 str 也可能是 list。"""
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x) for x in raw]
    try:
        return [str(x) for x in json.loads(raw)]
    except (TypeError, ValueError):
        return []


async def count() -> tuple[int, int]:
    """(规则主表条数, 向量表条数)。两者不一致说明有一边没灌成功。"""
    async with db.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT (SELECT count(*) FROM rule), (SELECT count(*) FROM rule_vec)")
        return await cur.fetchone()