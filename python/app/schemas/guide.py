"""Step 19 智能找货的 HTTP 出入参。

## 说明

LLM 结构化输出模型（`ParseResult` / `ExtractedClues` / `Verdict` / `VerdictList`）
不在这里，在 `app/chains/schemas.py`——它们是喂给模型的形状，不是 API 契约。

这里从 chains.schemas 重导出一次，仅仅是为了不让老 import 路径断掉。
**新代码请直接 `from app.chains.schemas import ...`。**
"""

from pydantic import BaseModel, Field

# 向后兼容重导出。老代码 `from app.schemas.guide import ParseResult` 仍然能用。
from app.chains.schemas import ExtractedClues, ParseResult, Verdict, VerdictList

__all__ = [
    "GuideRequest",
    "ParseResult",
    "ExtractedClues",
    "Verdict",
    "VerdictList",
]


class GuideRequest(BaseModel):
    """智能找货请求。

    query 上限 300 字：找货是一句话需求，不是写作文。
    超长输入既费 token 又容易让模型抓不住重点。
    """

    query: str = Field(..., min_length=2, max_length=300, description="用户的找货需求，口语描述即可")
