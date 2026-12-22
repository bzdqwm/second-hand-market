"""LangChain 结构化输出模型（给 with_structured_output 用）。

## 为什么和 app/schemas/ 分开

`app/schemas/` 是 **HTTP 契约**——定义 API 收什么、回什么，改了会影响前端和 Java。
这里的是 **LLM 契约**——定义模型输出什么形状，改了只影响提示词效果。

两者混在一起会出事：改一个 `description`（它是喂给模型的说明文字）
不该被误认为是 API 变更，反过来改 API 字段也不该动到模型输出。

## 为什么必须用 pydantic 而不是 dataclass

`with_structured_output` 要的是 JSON Schema，pydantic model 直接能给；
dataclass 得手写 schema，不值当，也容易和模型实际输出对不上。
"""

from pydantic import BaseModel, Field


class ParseResult(BaseModel):
    """parse 节点输出：把口语需求拆成结构化条件。"""

    category: str = Field(default="", description="商品类目，如「数码」「乐器」；判断不出就留空")
    budget_max: float | None = Field(default=None, description="预算上限（元）。用户没提就留 null")
    budget_min: float | None = Field(default=None, description="预算下限（元）。用户没提就留 null")
    keywords: list[str] = Field(default_factory=list, description="需求关键词，用来做语义检索")
    must_have: list[str] = Field(
        default_factory=list,
        description="必须有、少一个就不行的硬条件（如「独显」「卡农接口」）。放宽松条件进 keywords",
    )
    search_queries: list[str] = Field(
        default_factory=list,
        description=(
            "给搜索引擎用的查询词，必须是「名词 + 名词」形式，"
            "不许直接抄用户原话。例如用户说「能稳定玩老头环的笔记本」，"
            "这里应输出「艾尔登法环 配置要求」。1~3 条即可"
        ),
    )


class ExtractedClues(BaseModel):
    """enrich 步骤：从联网结果里提炼出的三类检索线索。"""

    features: list[str] = Field(
        default_factory=list,
        description="能体现需求的能力 / 参数特征，如「卡农接口」「XLR」「平衡输出」",
    )
    brands: list[str] = Field(
        default_factory=list,
        description="相关品牌或产品系列，如「Hotone」「Ampero」「NUX」；用来扩大召回",
    )
    models: list[str] = Field(
        default_factory=list,
        description="搜索资料里明确提到的具体型号，如「Ampero 一代」「MG-20」",
    )


class Verdict(BaseModel):
    """judge 节点：单件商品的判定结果。"""

    item_id: int = Field(..., description="商品 id，必须原样回填")
    matched: bool = Field(..., description="是否满足用户的硬条件")
    reason: str = Field(default="", description="一句话说明为什么符合 / 不符合，给用户看")
    evidence: str = Field(
        default="",
        description="依据来自哪里：卖家描述原文片段，或推断所依据的配置/资料。信息不足时留空",
    )
    insufficient: bool = Field(
        default=False,
        description="描述里没写相关参数、无法判断时为 true。这类商品会标成「⚠️ 描述没提」",
    )
    basis: str = Field(
        default="unknown",
        description=(
            "判断依据的种类，只能是这三个值之一：\n"
            "  explicit —— 卖家描述里明确写了（比如描述写了「能打英雄联盟」）；\n"
            "  inferred —— 描述没直说，但商品写明了型号/配置，而该配置的公开性能"
            "是众所周知的常识，可以合理推断（比如「R5-5500U + 16G」跑英雄联盟没问题）；\n"
            "  unknown  —— 型号、配置都没写，或写了但不足以判断，这时不要猜。"
        ),
    )


class VerdictList(BaseModel):
    """一次判断多件商品的结果。

    为什么需要这层包装：`with_structured_output` 的输出类型必须是一个 model，
    直接声明 `list[Verdict]` 是不行的（顶层 JSON 必须是 object 不是 array）。
    所以用一个 model 把列表包起来。
    """

    verdicts: list[Verdict] = Field(
        default_factory=list,
        description="每件商品一条判断，item_id 必须和输入一一对应",
    )
