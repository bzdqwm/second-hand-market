"""重建商品向量索引：从 MySQL 读全量商品，推给 Python /ai/index。

## 为什么需要这个脚本

Step 19 发现 `item_vec` 的 price / status / category_id 全是 NULL，
导致两件事静默失效：

    参考价统计（Step 15）    WHERE price IS NOT NULL 过滤后一条不剩
    智能找货（Step 19）      预算过滤、价位分档没有数据可算

根因是 `AiIndexClient` 长期只传了 id / 标题 / 描述（代码已修），
但**已经建好的旧索引不会自动补** —— 得跑一次全量重建。

## 为什么不写成 .ps1

本机是 Windows PowerShell 5.1，读 UTF-8 无 BOM 的 .ps1 会按 GBK 解析，
中文注释和字符串全部乱码、语法直接报错。Python 没这个问题。

## 关于「Python 不碰业务库」

那是**服务**的约束（Python 服务运行时只能连 PG）。
这个脚本是运维工具，跑一次就退出，用 mysql 客户端读数据，
再 HTTP 推给服务 —— 服务本身仍然没碰 MySQL。

## 用法

    cd python
    .\\.venv\\Scripts\\python.exe ..\\scripts\\reindex_items.py

需要 Python 服务已在 8000 跑着。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.request

MYSQL = r"D:\IT\Mysql\install\bin\mysql.exe"
API = "http://127.0.0.1:8000/ai/index"
BATCH_SIZE = 50

SQL = (
    "SELECT id, title, IFNULL(description,''), price, status, IFNULL(category_id,0) "
    "FROM market.item ORDER BY id;"
)


def read_items() -> list[dict]:
    """从 MySQL 读商品。

    为什么把 stdout 重定向到临时文件而不是用 capture_output：
    某些受限环境下子进程的管道 stdio 会拿到 EPERM，写文件最稳。
    """
    if not os.path.exists(MYSQL):
        sys.exit(f"找不到 mysql 客户端：{MYSQL}")

    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".tsv", delete=False, encoding="utf-8"
    )
    tmp.close()

    try:
        with open(tmp.name, "w", encoding="utf-8") as out:
            subprocess.run(
                [MYSQL, "-uroot", "-p123456", "--default-character-set=utf8mb4",
                 "-N", "-B", "-e", SQL],
                stdout=out,
                stderr=subprocess.DEVNULL,
                check=False,
            )

        with open(tmp.name, encoding="utf-8") as f:
            raw = f.read()
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

    items: list[dict] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        f = line.split("\t")
        if len(f) < 6:
            continue

        price = None
        if f[3].strip():
            try:
                price = float(f[3])
            except ValueError:
                price = None

        cat = None
        try:
            c = int(f[5])
            cat = c if c > 0 else None
        except ValueError:
            cat = None

        items.append({
            "itemId": int(f[0]),
            "title": f[1],
            "description": f[2] if f[2].strip() else None,
            "price": price,
            "status": f[4] if f[4].strip() else None,
            "categoryId": cat,
        })

    return items


def push(batch: list[dict]) -> dict:
    body = json.dumps({"mode": "batch", "items": batch}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        API, data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    print(f"读取 MySQL 商品数据：{MYSQL}", flush=True)
    items = read_items()
    print(f"读到 {len(items)} 条商品\n", flush=True)

    total = 0
    for i in range(0, len(items), BATCH_SIZE):
        chunk = items[i:i + BATCH_SIZE]
        try:
            r = push(chunk)
            total += r.get("indexed", 0)
            print(
                f"  批次 {i // BATCH_SIZE + 1}：写入 {r.get('indexed')} 条，"
                f"item_vec 现有 {r.get('itemVecCount')} 条",
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  批次 {i // BATCH_SIZE + 1} 失败：{exc}", flush=True)

    print(f"\n完成：共写入 {total} 条", flush=True)


if __name__ == "__main__":
    main()
