"""item_vec（商品向量表）的读写。"""

from app.core import db


async def upsert_many(rows: list[tuple]) -> int:
    """批量写入/更新商品向量（幂等），返回写入条数。

    rows 的每一项：(item_id, content, embedding, price, status, category_id)

    幂等靠 ON CONFLICT (item_id) DO UPDATE：
    同一个 item_id 重跑只覆盖，不会多出一行。

    price/status/category_id 允许为 None：老调用方不传也照写，
    只是这条记录不参与参考价统计（Step 15）。
    """
    if not rows:
        return 0

    async with db.pool.connection() as conn:
        # executemany 挂在游标上，不在连接上（psycopg3 的 AsyncConnection 没有这个方法）
        async with conn.cursor() as cur:
            await cur.executemany(
                """
                INSERT INTO item_vec (item_id, content, embedding, price, status, category_id, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, now())
                ON CONFLICT (item_id) DO UPDATE
                   SET content     = EXCLUDED.content,
                       embedding   = EXCLUDED.embedding,
                       price       = EXCLUDED.price,
                       status      = EXCLUDED.status,
                       category_id = EXCLUDED.category_id,
                       update_time = now()
                """,
                rows,
            )
    return len(rows)


async def search_similar(vector: list[float], top_k: int, min_sim: float,
                         category_id: int | None = None) -> list[tuple]:
    """按向量相似度找同类商品，返回 (item_id, price, status, similarity)。

    签名跟 retrieval.py 的约定一致：search(vector, k, min_sim)，返回行最后一项是相似度。

    第一级阈值用「距离 <= 1 - min_sim」而不是「相似度 >= min_sim」，
    是为了让 HNSW 索引真正生效——先算相似度再比较，索引就用不上了。

    category_id 传 None 表示不按类目过滤；
    传了类目就只在该类目内找，避免「相机」召回「相机包」这种跨类目噪声。
    """
    max_distance = 1 - min_sim
    async with db.pool.connection() as conn:
        cur = await conn.execute(
            """
            SELECT item_id,
                   price,
                   status,
                   1 - (embedding <=> %s::vector) AS similarity
            FROM item_vec
            WHERE price IS NOT NULL
              AND price > 0
              AND embedding <=> %s::vector <= %s
              AND (%s::bigint IS NULL OR category_id = %s::bigint)
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (vector, vector, max_distance, category_id, category_id, vector, top_k),
        )
        return await cur.fetchall()


async def count() -> int:
    """表里当前有多少条。"""
    async with db.pool.connection() as conn:
        cur = await conn.execute("SELECT count(*) FROM item_vec")
        return (await cur.fetchone())[0]