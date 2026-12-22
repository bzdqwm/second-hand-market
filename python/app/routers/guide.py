"""/ai/guide 路由（Step 19）：智能找货，SSE 流式。

## 帧协议（Java 只透传不解析，所以必须字节级一致）

    data: {"stage":"parse","data":{...}}
    data: {"stage":"search","step":1,"data":{"count":20}}
    data: {"stage":"search","step":2,"data":{"matched":1}}
    data: {"stage":"search","step":3,"data":{"degraded":false}}
    data: {"stage":"search","step":4,"data":{"count":3}}
    data: {"stage":"relax","data":{"round":1,"budget_max":6000}}
    data: {"stage":"answer","delta":"按你的条件…"}
    data: {"stage":"result","data":{"item_ids":[...],"tiers":[...]}}
    data: [DONE]

## 为什么 answer 之后还要一帧 result

Java 拿到 item_ids 才能去 MySQL 批量查商品详情（标题/封面/价格），
再回给前端渲染卡片。Python 不碰业务库，所以只能给 id。

## 为什么用「队列 + 哨兵」而不是超时轮询

图的执行是后台 task，事件由回调 emit 推进来。最直觉的写法是
`while not task.done(): setimeout(0.2) 去 get()`，但 `wait_for` 超时取消
`queue.get()` 时存在竞态：item 恰好在超时瞬间入队，可能被吞掉。
表现就是前端偶尔少显示一个步骤，很难查。
用 None 作哨兵、阻塞 get，就没有这个窗口。

## 降级

    L0  全功能
    L1  联网挂了 → 照样返回语义检索到的候选，并在文案里说明「参数可能没查到」
    L2  Python 整个挂了 → 这一层看不到，由 Java 前端处理（直接提示不可用）
"""

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.core.config import LLM_API_KEY
from app.schemas.guide import GuideRequest
from app.services import guide as guide_service

log = logging.getLogger("market.router.guide")

router = APIRouter(prefix="/ai", tags=["ai-guide"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",   # nginx 反代时禁止缓冲
    "Connection": "keep-alive",
}

# 哨兵：队列里出现它就表示「没有更多事件了」
_END = object()


def _frame(payload: dict) -> str:
    """拼一帧 SSE。

    用紧凑分隔符（不要 json.dumps 默认的 ", " / ": "）：
    一帧里能省下不少字节，答案增量那种密集推送时尤其明显；
    顺带也让「肉眼匹配字符串」这种调试方式不至于因为空格玄学失败。
    """
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return f"data: {body}\n\n"


def _pick_item_ids(result: dict[str, Any]) -> list[int]:
    """挑最终要展示给用户的候选 id。

    有确认符合的就只给确认的；一件都没有时给「描述未提及」的，
    让用户至少能看到「平台上大概有什么」，而不是一片空白。
    上限 8 条：再多前端一屏放不下，用户也不会看。
    """
    return [c.item_id for c in _pick_candidates(result)]


def _pick_candidates(result: dict[str, Any]) -> list[Any]:
    """按「确认符合优先，退而求其次给无法判断的」挑候选。"""
    candidates = result.get("candidates") or []
    confirmed = [c for c in candidates if getattr(c, "confirmed", False)]
    if confirmed:
        return confirmed[:8]

    uncertain = [c for c in candidates if getattr(c, "insufficient", False)]
    return uncertain[:8]


def _match_note(cand: Any) -> str:
    """把 Python 的判断结果翻译成前端直接显示的说明。

    为什么要分「描述明写」和「按配置推断」：这两种对用户的含义完全不同。
    「描述写了能打」是卖家承诺；「按配置推断能打」是系统根据型号算的，
    卖家没承诺。混成一句「已确认符合」，出了问题分不清该找谁说理。

    为什么不让前端自己编：判定依据（描述原文 / 配置推断 / 压根没提）
    只有 Python 那边知道，前端拿不到这个信息，硬编只会编错。
    """
    basis = (getattr(cand, "basis", "") or "unknown").lower()
    reason = (getattr(cand, "reason", "") or "").strip()

    if getattr(cand, "confirmed", False):
        if basis == "explicit":
            return f"✓ 描述里写明了：{reason}" if reason else "✓ 描述里写明了符合"
        if basis == "inferred":
            return f"按配置判断：{reason}" if reason else "按配置判断可以"
        return "✓ 符合"

    if getattr(cand, "insufficient", False):
        return "⚠️ 描述没提相关参数，建议问卖家"

    return f"不太符合：{reason}" if reason else "不太符合"


@router.post("/guide")
async def guide(req: GuideRequest):
    """智能找货：流式返回检索过程 + 推荐文案。

    不能写 response_model：返回的是事件流。
    """
    if not LLM_API_KEY:
        raise HTTPException(status_code=503, detail="LLM 未配置，智能找货不可用")

    async def event_stream():
        queue: asyncio.Queue[Any] = asyncio.Queue()
        holder: dict[str, Any] = {}

        async def emit(payload: dict) -> None:
            await queue.put(payload)

        async def runner() -> None:
            try:
                holder["result"] = await guide_service.run_guide(req.query, emit)
            except Exception as exc:  # noqa: BLE001 - 交给外层统一发错误帧
                holder["error"] = exc
            finally:
                await queue.put(_END)

        task = asyncio.create_task(runner())

        try:
            # 阻塞式取事件。哨兵到了就说明图跑完了
            while True:
                payload = await queue.get()
                if payload is _END:
                    break
                yield _frame(payload)

            await task

            if "error" in holder:
                raise holder["error"]

            result = holder.get("result") or {}

            picked = _pick_candidates(result)
            yield _frame({
                "stage": "result",
                "data": {
                    "item_ids": [c.item_id for c in picked],
                    # id → 判定说明。Java 用它填商品卡片的 matchNote
                    "item_notes": {str(c.item_id): _match_note(c) for c in picked},
                    "tiers": result.get("tiers") or [],
                    "degraded": result.get("degraded") or "",
                    "notice": result.get("notice") or "",
                    "matched": sum(
                        1 for c in (result.get("candidates") or [])
                        if getattr(c, "confirmed", False)
                    ),
                    "total": len(result.get("candidates") or []),
                },
            })
            yield "data: [DONE]\n\n"

        except Exception as exc:              # noqa: BLE001 - 流已开始，只能发错误帧
            log.warning("智能找货失败：query=%s err=%s", req.query[:30], exc)
            yield _frame({"error": str(exc)})
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                             headers=SSE_HEADERS)
