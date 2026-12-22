"""把本地照片批量传到 OSS，产出 objectKey 清单。

## 为什么要单独一个脚本

商品数据是 SQL，图片得先有 objectKey 才能引。上传走的是项目自己的
`POST /api/upload/image`（会自动压到 1920 边长、0.85 质量，单张上限 10MB），
而不是绕过 Java 直连 OSS —— 这样压缩、命名、目录规则都和正式发商品时完全一致，
免得造出来的数据和线上真实商品长得不一样。

## 用法

    cd python
    .\\.venv\\Scripts\\python.exe ..\\scripts\\seed_photos.py

输出写到 scripts/seed_photos.json。
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
import uuid
from pathlib import Path

BASE = os.environ.get("SEED_BASE", "http://127.0.0.1:8083")
PHOTO_DIR = Path(r"D:\照片类\高中")
OUT = Path(__file__).with_name("seed_photos.json")

# 上传用 aitest01 登录，但商品的 seller_id 写 2（testuser）。
# 为什么分开：上传接口只要求"已登录"，不关心是谁；而造出来的商品
# 必须挂在 testuser 名下（用户指定）。testuser 的密码不是 test123456，
# 与其去猜，不如用确定能登录的账号干"上传"这件与归属无关的事。
USER = "aitest01"
PASS = "test123456"

# 传几张：30 条商品循环用这 10 张。
# 为什么不多传：单张压完还有几百 KB，传 30 张纯属浪费，而商品图重复
# 在演示里完全看不出来（列表页只显示主图）。
WANT = 10

# 单张上限 10MB（FileService.MAX_SIZE），留点余量
MIN_BYTES = 200 * 1024
MAX_BYTES = 9 * 1024 * 1024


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


def pick_photos() -> list[Path]:
    """挑大小合适的照片。

    只按文件大小筛，不看内容 —— 这些是用户自己的照片，
    脚本没有任何理由去解析它们。
    """
    if not PHOTO_DIR.is_dir():
        raise SystemExit(f"照片目录不存在：{PHOTO_DIR}")

    exts = {".jpg", ".jpeg", ".png", ".webp"}
    candidates = [
        p for p in sorted(PHOTO_DIR.iterdir())
        if p.is_file() and p.suffix.lower() in exts and MIN_BYTES <= p.stat().st_size <= MAX_BYTES
    ]
    if len(candidates) < WANT:
        raise SystemExit(f"符合大小范围的照片只有 {len(candidates)} 张，不够 {WANT} 张")
    # 均匀取样，避免全是连拍的同一场景
    step = len(candidates) / WANT
    return [candidates[int(i * step)] for i in range(WANT)]


def upload(path: Path, token: str) -> dict:
    """multipart/form-data 手工拼。用 urllib 不引第三方 multipart 库。"""
    boundary = "----seed" + uuid.uuid4().hex
    content = path.read_bytes()
    # OSS 只认 jpg 的内容，扩展名无所谓；统一按 jpeg 声明
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{BASE}/api/upload/image", data=body, method="POST",
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Authorization": f"Bearer {token}",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    print(f"① 登录 {USER} ...")
    token = login()
    print("   成功\n")

    photos = pick_photos()
    print(f"② 上传 {len(photos)} 张照片 ...")

    keys: list[dict] = []
    for i, p in enumerate(photos, 1):
        size_mb = round(p.stat().st_size / 1024 / 1024, 2)
        print(f"   [{i}/{len(photos)}] {p.name}  {size_mb} MB ... ", end="", flush=True)
        try:
            data = upload(p, token)
        except Exception as e:  # noqa: BLE001
            print(f"失败：{e}")
            continue

        res = data.get("data") or {}
        key = res.get("objectKey")
        if not key:
            print(f"没有 objectKey：{data}")
            continue
        print(f"ok  {key}")
        keys.append({
            "file": p.name,
            "objectKey": key,
            "width": res.get("width"),
            "height": res.get("height"),
        })

    if not keys:
        raise SystemExit("一张都没传成功")

    OUT.write_text(json.dumps(keys, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n③ 写了 {len(keys)} 条到 {OUT}")


if __name__ == "__main__":
    sys.exit(main())
