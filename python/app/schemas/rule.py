"""规则库相关数据形状（Step 13）。

命名约定和 category.py 保持一致：Doc 是「文件里的一条」，Request 是外部传进来的，
Hit 是「检索命中一条」，Result 是「一次检索的完整结果」。
"""

from pydantic import BaseModel, Field


class RuleDoc(BaseModel):
    """app/data/rules.jsonl 里的一条规则（离线语料）。"""

    rule_id: str
    title: str
    category: str
    category_name: str | None = None
    level: str = "FORBIDDEN"          # FORBIDDEN 禁售 / RESTRICTED 限售
    condition: str
    examples: list[str] = Field(default_factory=list)
    exempt: str | None = None
    action: str | None = None
    source: str | None = None
    embed_text: str                   # 已拼好：title + category + condition + examples
    rule_ver: str = "v1"


class RuleHit(BaseModel):
    """一条检索命中。exempt 一定会带上——它是「命中后判断」的依据。"""

    rule_id: str
    title: str
    category: str
    level: str
    condition: str
    examples: list[str] = Field(default_factory=list)
    exempt: str | None = None
    action: str | None = None
    source: str | None = None
    rule_ver: str = "v1"              # 规则库版本，审核记录回溯用
    score: float = 0.0                # RRF 融合分，越大越靠前
    by: str = ""                      # vector / keyword / both，便于排查哪一路召回的
    vec_rank: int | None = None
    kw_rank: int | None = None
    kw_cover: int = 0                 # 关键词路命中了几个词元（排查用，不参与判断）


class RuleSearchRequest(BaseModel):
    text: str                         # 商品标题+描述拼成的一句话
    top_k: int = 5                    # 融合后取几条


class RuleSearchResult(BaseModel):
    query: str
    hits: list[RuleHit] = Field(default_factory=list)
    took_ms: int = 0
    vec_hits: int = 0                 # 向量路召回条数
    kw_hits: int = 0                  # 关键词路召回条数


class RuleIndexResult(BaseModel):
    total: int
    written: int
    elapsed_ms: int
    tokenizer: str                    # jieba / bigram，说明关键词路用的什么分词