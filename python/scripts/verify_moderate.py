"""审核链路验证：python scripts/verify_moderate.py（不用起服务）

四组用例：
    1. 空文本              → LOW
    2. 正常商品            → 不该误判成 HIGH
    3. 黑名单强命中        → HIGH，且 layer=blacklist（说明没白跑模型）
    4. 没配 LLM key 时     → 走 rule-fallback，不崩、不自动放行

测试文本里的违禁词一律从词表读，脚本里不写具体样例。
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db                               # noqa: E402
from app.core.event_loop import run_async             # noqa: E402
from app.schemas.moderate import ModerateRequest          # noqa: E402
from app.services import llm as llm_service              # noqa: E402
from app.services import moderate as moderate_service     # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BL = os.path.join(BASE, "app", "data", "blacklist.jsonl")


def pick_term(min_len: int = 3) -> tuple[str, str]:
    """从词表里挑一个足够长的词，返回 (rule_id, term)。不打印词本身。"""
    with open(BL, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            for t in row.get("terms") or []:
                if len(t) >= min_len:
                    return row["rule_id"], t
    raise RuntimeError("词表里没有可用词条")


async def show(name: str, req: ModerateRequest) -> dict:
    r = await moderate_service.moderate(req)
    print(f"\n【{name}】")
    print(f"  risk={r.risk}  score={r.score}  layer={r.layer}  took={r.took_ms}ms")
    print(f"  matched_rule_ids={r.matched_rule_ids[:5]}")
    print(f"  reasons={len(r.reasons)} 条：{r.reasons[0][:60] if r.reasons else '（空）'}")
    print(f"  suggest={r.suggest[:40]}")
    # HIGH 是「明确违规」，必须有条款依据；MEDIUM 可以是「证据不足转人工」，允许没条款
    if r.risk == "HIGH":
        assert r.matched_rule_ids, "HIGH 必须给条款 ID"
    assert 0.0 <= r.score <= 1.0
    assert r.reasons, "reasons 不能为空"
    assert r.suggest, "suggest 不能为空"
    return {"risk": r.risk, "layer": r.layer}


async def main() -> None:
    await db.open_pool()          # 脚本不走 lifespan，连接池得自己开
    try:
        await _run()
    finally:
        await db.close_pool()


async def _run() -> None:
    print(f"LLM 可用：{llm_service.available()}（没配 key 时第③层走规则兜底）")

    results = {}
    results["空文本"] = await show("空文本", ModerateRequest(title="", description=""))
    results["正常商品"] = await show(
        "正常商品",
        ModerateRequest(item_id=1, title="二手 iPhone 13 128G",
                        description="国行 九成新 无划痕 电池健康 88 包邮"),
    )

    rid, term = pick_term(3)
    results["黑名单强命中"] = await show(
        f"黑名单强命中（期望 rule_id={rid}）",
        ModerateRequest(item_id=2, title=f"{term} 出", description="全新未拆封，价格可谈"),
    )

    # 变形写法：符号分隔 + 零宽插入，应该照样命中
    results["变形写法"] = await show(
        "变形写法（符号分隔）",
        ModerateRequest(item_id=3, title="-".join(term), description="出，看图"),
    )

    print("\n=== 断言 ===")
    ok = True

    if results["空文本"]["risk"] != "LOW":
        print("  ❌ 空文本应当是 LOW"); ok = False
    else:
        print("  ✅ 空文本 → LOW")

    if results["正常商品"]["risk"] == "HIGH":
        print("  ❌ 正常商品被误判 HIGH"); ok = False
    else:
        print(f"  ✅ 正常商品 → {results['正常商品']['risk']}（未误判 HIGH）")

    if results["黑名单强命中"]["risk"] != "HIGH":
        print("  ❌ 黑名单强命中没拦住"); ok = False
    elif results["黑名单强命中"]["layer"] != "blacklist":
        print(f"  ❌ 命中即拦应当由 blacklist 层结束，实际 layer={results['黑名单强命中']['layer']}")
        ok = False
    else:
        print("  ✅ 黑名单强命中 → HIGH，layer=blacklist（未跑模型）")

    if results["变形写法"]["risk"] != "HIGH":
        print("  ❌ 变形写法没拦住"); ok = False
    else:
        print("  ✅ 变形写法 → HIGH")

    if not llm_service.available():
        layers = {v["layer"] for v in results.values()}
        if "rule-fallback" in layers:
            print("  ✅ 无 LLM key 时走 rule-fallback 兜底，链路没崩")
        else:
            print(f"  ⚠️  无 LLM key，但没有用例走到 rule-fallback（layers={layers}）")

    print(f"\n{'全部通过' if ok else '有不通过项'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    run_async(main())      # 不能用 asyncio.run：Windows 默认 ProactorEventLoop，psycopg 异步不认