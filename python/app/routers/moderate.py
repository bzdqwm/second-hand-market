"""/ai/moderate 路由（Step 14）。

一次调用跑完四层，返回五个必输字段。Java 侧 HttpAiAuditClient 直接打这个接口。
"""

import logging

from fastapi import APIRouter

from app.schemas.moderate import ModerateRequest, ModerateResponse
from app.services import llm as llm_service
from app.services import moderate as moderate_service

log = logging.getLogger("market.router.moderate")

router = APIRouter(prefix="/ai", tags=["ai-moderate"])


@router.post("/moderate", response_model=ModerateResponse)
async def moderate(req: ModerateRequest):
    """内容审核：黑名单 → 规则检索 → LLM 判定 → 裁决。

    risk=LOW 可直接上架；MEDIUM/HIGH 都进人工队列（HIGH 表示明确违规）。
    """
    result = await moderate_service.moderate(req)
    log.info("审核完成 item=%s risk=%s score=%s layer=%s 条款=%s",
             req.item_id, result.risk, result.score, result.layer, result.matched_rule_ids)
    return result


@router.get("/moderate/status")
async def moderate_status():
    """审核链路自检：LLM 有没有配、黑名单词表多大。排查「为什么全进人工」时先看这个。"""
    from app.services import blacklist as blacklist_service
    from app.services import rule as rule_service

    return {
        "llm_available": llm_service.available(),
        "llm_model": llm_service.LLM_MODEL,
        "llm_base_url": llm_service.LLM_BASE_URL,
        "blacklist": blacklist_service.stats(),
        "tokenizer": rule_service.TOKENIZER,
        "rule_top_k": rule_service.FINAL_TOP_K,
    }