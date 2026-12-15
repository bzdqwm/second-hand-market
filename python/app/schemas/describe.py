"""Pydantic 模型：/ai/describe 的入参（Step 16）。

出参没有模型——这是流式接口，一个 chunk 一个 chunk 往外吐，不是一次性返回的 JSON。
"""

from pydantic import BaseModel, Field


class DescribeRequest(BaseModel):
    """文案优化请求。

    raw 允许为空：用户可能只填了标题就想让 AI 先起个头。
    但为空时提示词会明确要求「不许编造细节」——没有素材就只能写得笼统。
    """

    title: str = Field(..., min_length=2, max_length=200, description="商品标题")
    raw: str | None = Field(None, max_length=5000, description="用户手写的口语描述，可空")