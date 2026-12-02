"""/ai/blacklist/* 路由（Step 13 第 5 项）。

单独拆一个 router 而不是塞进 rule.py：
    黑名单是「精确命中即拦」，规则检索是「召回给 LLM 判」，
    两者在 Step 14 里是不同层，接口分开后续接也清楚。
"""

import logging

from fastapi import APIRouter

from app.schemas.blacklist import (
    BlacklistRequest,
    BlacklistResult,
    BlacklistStats,
)
from app.services import blacklist as blacklist_service

log = logging.getLogger("market.router.blacklist")

router = APIRouter(prefix="/ai", tags=["ai-blacklist"])


@router.post("/blacklist/check", response_model=BlacklistResult)
async def check_blacklist(req: BlacklistRequest):
    """文本 → 黑名单命中（变形/拼音/混排字符都在归一化层抹平）。

    hit=true 表示命中，调用方（Step 14）应当直接拦截，不再走 LLM。
    """
    return blacklist_service.check(req.text)


@router.get("/blacklist/stats", response_model=BlacklistStats)
async def blacklist_stats():
    """词表规模。改完词表怀疑没生效时先看这个。"""
    return blacklist_service.stats()


@router.post("/blacklist/reload", response_model=BlacklistStats)
async def blacklist_reload():
    """强制重载词表（正常情况下按文件 mtime 自动重载，不用调）。"""
    n = blacklist_service.reload()
    log.info("黑名单手动重载完成：%s 个模式", n)
    return blacklist_service.stats()