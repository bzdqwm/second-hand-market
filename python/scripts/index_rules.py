"""离线灌入库：python scripts/index_rules.py

做的事和 POST /ai/rule/index 完全一样，只是不用先起 FastAPI：
    开 PG 连接池 → 加载 bge-m3 → 读 data/rules.jsonl → 灌 rule + rule_vec

为什么不直接开服务调接口：灌库要等模型加载 30 秒 + 编码一两分钟，
先确认语料和表结构没问题再开服务，排查更简单。
"""

import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db, embedding          # noqa: E402
from app.core.event_loop import run_async    # noqa: E402
from app.dao import rule_dao                # noqa: E402
from app.services import rule as rule_service  # noqa: E402


async def main():
    await db.open_pool()
    try:
        print("PG 连接池就绪，开始加载 embedding 模型…")
        await asyncio.to_thread(embedding.load_model)

        started = time.perf_counter()
        written_rules, written_vecs = await rule_service.sync_rules()
        elapsed = time.perf_counter() - started

        total, vec_total = await rule_dao.count()
        print(f"分词器：{rule_service.TOKENIZER}")
        print(f"写入：rule={written_rules} 条，rule_vec={written_vecs} 条")
        print(f"表内现有：rule={total} 条，rule_vec={vec_total} 条")
        print(f"耗时：{elapsed:.1f} 秒")
        if total != vec_total:
            print("⚠️ 两张表条数不一致，说明有一边没写成功")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    # 不能用 asyncio.run：Windows 默认 ProactorEventLoop，psycopg 异步不认
    run_async(main())