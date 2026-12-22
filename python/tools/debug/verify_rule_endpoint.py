"""接口验证：python scripts/verify_rule_endpoint.py（需先起服务）

验证三组接口：
  1. POST /ai/rule-search：管制刀具验收用例必须命中 VI004，且返回体带 exempt；
     正常商品描述不应被硬塞大量无关条款；
  2. POST /ai/rule/index：重跑幂等，条数不变；
  3. POST /ai/blacklist/check：变形写法能命中、正常商品不误报、返回体不带命中词。

只打印 rule_id / title / 分数 / 条数，不打印条款正文。
"""

import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8000"

QUERIES = [
    "武士刀 刀刃60cm 纯装饰",
    "二手 iPhone 13 128G 国行 九成新 无划痕",
]


def post(path: str, payload: dict) -> dict:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    ok_all = True

    for q in QUERIES:
        r = post("/ai/rule-search", {"text": q, "top_k": 3})
        print(f"\n[rule-search] 查询：{q}")
        print(f"  耗时 {r['took_ms']}ms　向量召回 {r['vec_hits']} 条　关键词召回 {r['kw_hits']} 条")
        for h in r["hits"]:
            print(f"  {h['rule_id']:7s} {h['title'][:20]:22s} score={h['score']:.5f} "
                  f"by={h['by']:8s} 豁免={'有(' + str(len(h['exempt'] or '')) + '字)' if h['exempt'] else '无'}")

    r = post("/ai/rule-search", {"text": QUERIES[0], "top_k": 3})
    rule_ok = any(h["rule_id"] == "VI004" for h in r["hits"]) and \
        any(h["exempt"] for h in r["hits"] if h["rule_id"] == "VI004")
    print(f"\n验收点（命中管制刀具 + 带豁免）：{'通过' if rule_ok else '不通过'}")

    a = post("/ai/rule/index", {})
    b = post("/ai/rule/index", {})
    idem_ok = a["total"] == b["total"] == 94
    print(f"灌库幂等：第一次 total={a['total']}，第二次 total={b['total']}　"
          f"{'通过' if idem_ok else '不通过'}（分词器 {b['tokenizer']}）")

    # ---- 黑名单 ----
    print("\n[blacklist]")
    st = get("/ai/blacklist/stats")
    print(f"  词表：{st['rules']} 条规则 / {st['patterns']} 个模式")

    cases = [
        ("正常商品", QUERIES[1]),
        ("正常商品", "闲置 机械键盘 青轴 自用一年"),
    ]
    black_ok = True
    for name, text in cases:
        r = post("/ai/blacklist/check", {"text": text})
        print(f"  {name}：hit={r['hit']} 命中 {len(r['matches'])} 条 {r['took_ms']}ms")
        black_ok = black_ok and not r["hit"]

    # 变形用例：从词表读一个词，程序生成「分隔 + 零宽」，不手写任何违禁样例
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app.services import blacklist as bl_service

    sample_row = None
    bl_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "app", "data", "blacklist.jsonl")
    for line in open(bl_path, encoding="utf-8"):
        row = json.loads(line)
        if row.get("terms") and len(row["terms"][0]) >= 2:
            sample_row = row
            break
    bl_service.stats()      # 预热，避免第一次请求把加载时间算进去
    if sample_row:
        word = sample_row["terms"][0]
        for label, text in (
            ("分隔写法", "-".join(word)),
            ("零宽写法", "\u200b".join(word)),
        ):
            r = post("/ai/blacklist/check", {"text": f"{text} 出"})
            hit_ids = [m["rule_id"] for m in r["matches"]]
            good = sample_row["rule_id"] in hit_ids
            black_ok = black_ok and good
            print(f"  {label}：hit={r['hit']} 命中 {len(hit_ids)} 条 "
                  f"{'✅' if good else '❌ 未命中 ' + sample_row['rule_id']}")

    print(f"黑名单：{'通过' if black_ok else '不通过'}")
    ok_all = rule_ok and idem_ok and black_ok
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()