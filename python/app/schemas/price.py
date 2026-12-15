"""Pydantic 模型：/ai/price 的入参与出参（Step 15）。

字段名跟规格表对齐（snake_case），和 /ai/moderate 保持一致；
/ai/index 那套是 camelCase，历史原因，别顺手统一——Java 那边已经按那个调了。
"""

from pydantic import BaseModel, Field


class PriceRequest(BaseModel):
    """估价请求。

    只要标题：描述里常混着「诚心要的来」「支持验机」这类口水话，
    对「这是什么商品」没有帮助，反而会稀释向量。
    """

    title: str = Field(..., min_length=1, max_length=200, description="商品标题")
    category_id: int | None = Field(None, gt=0, description="类目 ID，传了就只在同类目里找")
    top_k: int = Field(20, ge=1, le=100, description="召回多少条候选再统计")


class PriceHit(BaseModel):
    """一条参与统计的候选商品（排查用，前端不展示）。"""

    item_id: int
    price: float
    similarity: float


class PriceResponse(BaseModel):
    """估价结果。

    source 说明这批价格是从哪一级取的：
      SOLD    已售出商品的价格（最可信）
      ON_SALE 在售商品的标价（卖家可能标高，仅供参考）
      NONE    没有可用数据 —— 此时 min/max/median 全是 null，sample_size=0

    宁可返回 null 也不编数字：编出来的区间会误导卖家，比没有更糟。
    """

    min: float | None = None
    max: float | None = None
    median: float | None = None
    sample_size: int = 0
    source: str = "NONE"

    hits: list[PriceHit] = Field(default_factory=list)
    took_ms: int = 0