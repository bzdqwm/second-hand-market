"""/ai/price 路由（Step 15）。"""

import logging

from fastapi import APIRouter, HTTPException

from app.core.embedding import is_loaded
from app.schemas.price import PriceRequest, PriceResponse
from app.services import price as price_service

log = logging.getLogger("market.router.price")

router = APIRouter(prefix="/ai", tags=["ai-price"])


@router.post("/price", response_model=PriceResponse)
async def estimate_price(req: PriceRequest):
    """按标题找同类商品，返回价格区间和样本量。

    返回 null 是正常结果（冷门类目没有历史数据），不是错误；
    前端拿到 source=NONE 就显示「暂无参考价」，别自己编一个数字。
    """
    if not is_loaded():
        # 模型没加载完：跟 /ai/index 保持一致，明确 503 让调用方稍后重试
        raise HTTPException(status_code=503, detail="embedding 模型尚未就绪")

    return await price_service.estimate(
        title=req.title,
        category_id=req.category_id,
        top_k=req.top_k,
    )