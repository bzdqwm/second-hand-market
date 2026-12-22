"""端到端测试 /api/ai/guide：登录 → 流式调用 → 结构化打印。

## 为什么用 Python 而不是 PowerShell

本机是 Windows PowerShell 5.1：读 UTF-8 无 BOM 的 .ps1 会按 GBK 解析，
中文注释直接导致语法报错；而且 `Invoke-WebRequest` 默认按 ISO-8859-1
解码响应体，中文全是乱码。Python 两个问题都没有。

## 用法

    python scripts/test_guide.py "有没有带卡农接口的效果器"
    python scripts/test_guide.py "预算 3000 以内的 iPad"
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8083"
USER = "aitest01"
PASS = "test123456"


def login() -> str:
    body = json.dumps({"username": USER, "password": PASS}).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/api/auth/login", data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    token = (data.get("data") or {}).get("token")
    if not token:
        raise SystemExit(f"登录失败：{data}")
    return token


def run_guide(query: str, token: str) -> None:
    body = json.dumps({"query": query}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/api/ai/guide", data=body, method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "text/event-stream",
            "Authorization": f"Bearer {token}",
        },
    )

    started = time.monotonic()
    answer_parts: list[str] = []
    item_count = 0

    with urllib.request.urlopen(req, timeout=300) as resp:
        print(f"HTTP {resp.status}\n")
        for raw_line in resp:
            line = raw_line.decode("utf-8").rstrip("\r\n")
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                print("[DONE]")
                continue
            try:
                frame = json.loads(payload)
            except json.JSONDecodeError:
                continue

            if frame.get("error"):
                print(f"[ERROR] {frame['error']}")
                continue

            stage = frame.get("stage")
            data = frame.get("data")

            if stage == "answer":
                answer_parts.append(frame.get("delta") or "")
            elif stage == "items":
                items = data or []
                item_count = len(items)
                print(f"[items] 共 {item_count} 件")
                for it in items:
                    note = it.get("matchNote") or ""
                    cover = it.get("coverUrl") or ""
                    # 只显示是不是签名 URL，不把整条带 Signature 的地址刷出来
                    cover_state = "签名URL✓" if "Signature=" in cover else (
                        "空" if not cover else f"❌非签名:{cover[:40]}"
                    )
                    print(f"        #{it.get('id')} {it.get('title')}  "
                          f"¥{it.get('price')}  [{cover_state}]  {note}")
            elif stage == "result":
                ids = ",".join(str(x) for x in (data.get("item_ids") or []))
                print(f"[result] item_ids=[{ids}] "
                      f"degraded='{data.get('degraded')}' "
                      f"matched={data.get('matched')}/{data.get('total')}")
                if data.get("notice"):
                    print(f"         notice: {data['notice']}")
                for t in (data.get("tiers") or []):
                    print(f"         分档 {t.get('label')}: "
                          f"{t.get('min_price'):.0f}~{t.get('max_price'):.0f} 元 "
                          f"({t.get('count')} 件)")
            elif stage == "search":
                print(f"[search.{frame.get('step')}] {json.dumps(data, ensure_ascii=False)}")
            elif stage:
                print(f"[{stage}] {json.dumps(data, ensure_ascii=False)}")

    elapsed = int((time.monotonic() - started) * 1000)
    print(f"\n耗时 {elapsed} ms")
    print("\n=== 推荐文案 ===")
    print("".join(answer_parts))
    print(f"\n=== 商品卡片：{item_count} 件 ===")


def main() -> None:
    query = sys.argv[1] if len(sys.argv) > 1 else "有没有 iPad，预算 3000 以内"
    print(f"① 登录 {USER} ...")
    token = login()
    print(f"   成功\n")
    print(f"② 调用 /api/ai/guide：{query}\n")
    run_guide(query, token)


if __name__ == "__main__":
    main()
