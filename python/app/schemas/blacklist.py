"""黑名单检查的数据形状（Step 13 第 5 项）。

刻意**不含命中的具体词**：命中词本身就是敏感内容，回给前端/日志没好处。
审核台只需要知道「因 VI004 · 管制刀具 被拦」，位置用 spans 高亮原文即可。
"""

from pydantic import BaseModel, Field


class BlacklistRequest(BaseModel):
    text: str


class BlacklistMatch(BaseModel):
    rule_id: str
    title: str = ""
    level: str = ""                    # FORBIDDEN / RESTRICTED
    category: str = ""
    via: str = "term"                  # term / pinyin / pinyin_initial
    confidence: str = "high"           # high / medium / low
    hits: int = 0                      # 命中几处
    spans: list[list[int]] = Field(default_factory=list)   # 原文 [start, end)，最多 8 处


class BlacklistResult(BaseModel):
    hit: bool
    matches: list[BlacklistMatch] = Field(default_factory=list)
    took_ms: int = 0
    patterns: int = 0                  # 当前词表展开后的模式数（排查用）


class BlacklistStats(BaseModel):
    rules: int
    patterns: int