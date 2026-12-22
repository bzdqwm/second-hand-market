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
                         category_id: int | None = None,
                         category_ids: list[int] | None = None,
                         require_price: bool = True) -> list[tuple]:
    """按向量相似度找同类商品，返回 (item_id, price, status, similarity)。

    签名跟 retrieval.py 的约定一致：search(vector, k, min_sim)，返回行最后一项是相似度。

    第一级阈值用「距离 <= 1 - min_sim」而不是「相似度 >= min_sim」，
    是为了让 HNSW 索引真正生效——先算相似度再比较，索引就用不上了。

    category_id  传 None 表示不按类目过滤；传单个类目就只在该类目内找。
    category_ids 传列表时按 ANY 匹配，用来支持「数码」这种包含多个子类的父类目。
                 两个参数同时给时 category_ids 优先。

    require_price 的分工（Step 19 加的）：
        True  ——参考价统计用（Step 15）。没有价格的数据对算分位数毫无用处，必须过滤。
        False ——智能找货用。没价格只是「展示时不好看」，不该因此搜不到商品。
                 实测踩过：item_vec 早期建的索引 price 全是 NULL，
                 找货的语义检索直接返回 0 条，功能整个哑掉。

    ## 为什么后来加了 category_ids

    用户搜「3000-4000 能 120 帧玩三角洲的手机」，parse 明确解析出 category=手机，
    但检索压根没用它——只拿 keywords 做语义匹配。结果「120帧」「三角洲」
    这两个词在游戏本描述里出现得最多，把手机全挤掉了，返回 4 台笔记本。
    用户当场质疑：我要买手机你推电脑？

    类目是**硬约束**不是参考：用户说手机，就只能给他手机。
    """
    max_distance = 1 - min_sim
    price_clause = "AND price IS NOT NULL AND price > 0" if require_price else ""

    # 类目条件：列表优先，其次单值，都没有就不限
    if category_ids:
        cat_clause = "AND category_id = ANY(%s::bigint[])"
        cat_arg: Any = list(category_ids)
    elif category_id is not None:
        cat_clause = "AND category_id = %s::bigint"
        cat_arg = category_id
    else:
        cat_clause = ""
        cat_arg = None

    async with db.pool.connection() as conn:
        cur = await conn.execute(
            f"""
            SELECT item_id,
                   price,
                   status,
                   1 - (embedding <=> %s::vector) AS similarity
            FROM item_vec
            WHERE embedding <=> %s::vector <= %s
              {cat_clause}
              {price_clause}
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (vector, vector, max_distance, *((cat_arg,) if cat_clause else ()), vector, top_k),
        )
        return await cur.fetchall()


async def count() -> int:
    """表里当前有多少条。"""
    async with db.pool.connection() as conn:
        cur = await conn.execute("SELECT count(*) FROM item_vec")
        return (await cur.fetchone())[0]


async def get_contents(item_ids: list[int]) -> dict[int, str]:
    """批量取候选的文本内容（标题\\n描述），返回 item_id → content。

    Step 19 用：LLM 判断「描述里有没有写这个参数」必须看到文本。
    这份文本本来就在 item_vec 里（建索引时写进去的），
    所以不用反过来查 MySQL，守住了「Python 不碰业务库」的约束。
    """
    if not item_ids:
        return {}

    async with db.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT item_id, content FROM item_vec WHERE item_id = ANY(%s)",
            (list(item_ids),),
        )
        rows = await cur.fetchall()

    return {item_id: (content or "") for item_id, content in rows}


async def search_by_text(terms: list[str], top_k: int = 10,
                         category_ids: list[int] | None = None) -> list[tuple]:
    """按关键词在 content 里做模糊匹配，返回 (item_id, price, status, 命中词)。

    Step 19 的三线检索用这个：
        ② 品牌系列线索 → search_by_text(["Hotone", "Ampero", "NUX"])
        ③ 具体型号线索 → search_by_text(["Ampero 一代", "MG-20"])

    为什么能在 PG 里做：`item_vec.content` 存的就是「标题\\n描述」，
    品牌和型号码都在里面。这样 Python 就不用反过来连 MySQL 查 title，
    保住了「Python 不碰业务库」的约束。

    为什么用 ILIKE 不用 LIKE：型号大小写经常不一致（Ampero / ampero / AMPERO）。

    返回第四项「命中词」是为了排序——被更多线索命中的商品应该排在前面。

    category_ids：用户明确说了类目时传进来。线索检索同样要受类目约束，
    否则用户要手机、线索里有个「笔记本」品牌词，就会把笔记本捞进来。
    """
    if not terms:
        return []

    # 去空、去重，保持原顺序
    clean: list[str] = []
    for t in terms:
        t = (t or "").strip()
        if t and t not in clean:
            clean.append(t)
    if not clean:
        return []

    # 每个词一个 OR 分支，参数化传值防注入。
    # 词里的 % 和 _ 是 LIKE 的元字符，必须转义，否则搜「100%」会变成通配
    conditions = []
    params: list[str] = []
    for t in clean:
        escaped = t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append("content ILIKE %s ESCAPE '\\'")
        params.append(f"%{escaped}%")

    where = " OR ".join(conditions)
    params.append(top_k)

    cat_clause = ""
    if category_ids:
        cat_clause = "AND category_id = ANY(%s::bigint[])"
        # 参数顺序：content 词 → 类目 → top_k。
        # 上面已经把 top_k 追加过了，这里得插到它前面。
        params.insert(len(params) - 1, list(category_ids))

    async with db.pool.connection() as conn:
        cur = await conn.execute(
            f"""
            SELECT item_id, price, status, content
            FROM item_vec
            WHERE price IS NOT NULL
              AND price > 0
              {cat_clause}
              AND ({where})
            ORDER BY item_id
            LIMIT %s
            """,
            params,
        )
        rows = await cur.fetchall()

    # 把「命中了哪几个词」算出来，供上层排序用
    out = []
    for item_id, price, status, content in rows:
        body = content or ""
        hit_terms = [t for t in clean if t.lower() in body.lower()]
        out.append((item_id, price, status, hit_terms))
    return out