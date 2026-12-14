"""内容审核 /ai/moderate 的数据形状（Step 14）。

计划书钉死的五个必输字段：risk / score / matched_rule_ids / reasons / suggest。
其余（layer / hits / took_ms）只给排查和审核台展示用，不参与 Java 侧契约 ——
Java 的 AuditResult 只认 risk / score / reason 三个，多个字段过去会被 Jackson 忽略。
"""

from typing import Literal

from pydantic import BaseModel, Field

RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]


class ModerateRequest(BaseModel):
    item_id: int | None = None          # Java 侧传，只用于日志串联，不参与判定
    title: str = ""
    description: str = ""


class RuleBrief(BaseModel):
    """审核台展示用：命中了哪条、什么标题。故意不带条款正文，页面不需要。"""

    rule_id: str
    title: str = ""
    score: float = 0.0
    level: str = ""


class ModerateResponse(BaseModel):
    risk: RiskLevel
    score: float = Field(ge=0.0, le=1.0)
    matched_rule_ids: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    suggest: str = ""

    # ---- 附加信息（排查 / 审核台）----
    layer: str = ""                     # blacklist / llm / llm-fallback / rule-fallback
    rule_version: str = ""              # 本次判定依据的规则库版本，审核记录要落库
    hits: list[RuleBrief] = Field(default_factory=list)
    took_ms: int = 0


class LLMVerdict(BaseModel):
    """LLM 结构化输出的形状。

    刻意保持扁平：`with_structured_output` 会把每个字段塞进 function calling 的参数表，
    嵌套越深越容易触发 DeepSeek 侧的 schema 兼容问题。
    """

    risk: RiskLevel
    score: float
    matched_rule_ids: list[str]
    reasons: list[str]
    suggest: str