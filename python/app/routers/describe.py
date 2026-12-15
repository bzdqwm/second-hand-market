"""/ai/describe 路由（Step 16）：流式生成规范文案。

SSE 协议约定（Java 和前端都按这个解析）：
    data: {"delta": "一块文本"}
    （空行）
    ...
    data: [DONE]
    （空行）

出错时发一帧 {"error": "..."} 再结束，而不是直接断开：
直接断前端只知道「流没了」，不知道是正常结束还是挂了，没法给用户提示。
"""

import json
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.describe import DescribeRequest
from app.services import describe as describe_service

log = logging.getLogger("market.router.describe")

router = APIRouter(prefix="/ai", tags=["ai-describe"])

# 流式响应必须关掉一切缓冲，否则字会攒一堆才一次性吐出来，白流了
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",   # nginx 反代时禁止缓冲
    "Connection": "keep-alive",
}


def _frame(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/describe")
async def describe(req: DescribeRequest):
    """流式输出规范文案。

    注意这里不能写 response_model：返回的是事件流，不是一次性 JSON。
    """
    if not describe_service.available():
        # 没配 key：明确 503，别让前端对着空流干等
        raise HTTPException(status_code=503, detail="LLM 未配置，文案优化不可用")

    async def event_stream():
        try:
            async for delta in describe_service.stream(req.title, req.raw):
                yield _frame({"delta": delta})
            yield "data: [DONE]\n\n"
        except Exception as exc:              # noqa: BLE001 - 流已经开始，只能发错误帧
            log.warning("文案流式生成失败：title=%s err=%s", req.title[:20], exc)
            yield _frame({"error": str(exc)})

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                             headers=SSE_HEADERS)