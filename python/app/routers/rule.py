"""/ai/rule/index 与 /ai/rule-search 路由（Step 13）。"""

import logging
import time

from fastapi import APIRouter, HTTPException

from app.core.embedding import is_loaded
from app.dao import rule_dao
from app.schemas.rule import (
    RuleIndexResult,
    RuleSearchRequest,
    RuleSearchResult,
)
from app.services import rule as rule_service

log = logging.getLogger("market.router.rule")

router = APIRouter(prefix="/ai", tags=["ai-rule"])


@router.post("/rule/index", response_model=RuleIndexResult)
async def rebuild_rule_index():
    """把 data/rules.jsonl 灌进 rule + rule_vec（改了语料后调一次）。

    幂等：跑几次都是同样条数，不会翻倍。
    """
    if not is_loaded():
        raise HTTPException(status_code=503, detail="embedding 模型尚未就绪")

    started = time.perf_counter()
    written_rules, written_vecs = await rule_service.sync_rules()
    total, vec_total = await rule_dao.count()

    return RuleIndexResult(
        total=total,
        written=min(written_rules, written_vecs),
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        tokenizer=rule_service.TOKENIZER,
    )


@router.post("/rule-search", response_model=RuleSearchResult)
async def search_rules(req: RuleSearchRequest):
    """商品文本 → 双路召回 → RRF → Top-3（含豁免条款）。

    返回的每一条都带 exempt：命中之后能不能放行，要靠它判断。
    """
    if not is_loaded():
        raise HTTPException(status_code=503, detail="embedding 模型尚未就绪")

    return await rule_service.search(req.text, req.top_k)