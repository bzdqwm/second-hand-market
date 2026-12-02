"""LLM 判定层（Step 14 第③层）。

计划书定的选型：LangChain + `ChatOpenAI(base_url=DeepSeek)` + `with_structured_output`。
单包一层是因为有三件事要在这一层兜住：

1. **没配 API Key 时链路不能崩** —— 返回 None，上游走规则兜底（Step 12 定的口径：
   AI 不可用不影响主流程，宁可转人工，不可自动放行）；
2. **`with_structured_output` 在 DeepSeek 上依赖 function calling**，个别版本不稳 ——
   失败后退到「提示词强制 JSON + Pydantic 校验」，两条都走不通才认输；
3. **调用要留痕**（耗时、走的哪条路），后面 eval 拆 badcase 要用。

注意：这里会把召回的条款正文拼进提示词。那是运行时行为，代码里不出现任何具体词条。
"""

import json
import logging
import re

from app.core.config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MAX_RETRY,
    LLM_MODEL,
    LLM_TIMEOUT,
)
from app.schemas.moderate import LLMVerdict
from app.schemas.rule import RuleHit

log = logging.getLogger("market.llm")

SYSTEM_PROMPT = """你是二手交易平台的内容审核员，负责判断一件待发布的商品是否违规。

判定原则（按优先级）：
1. 只依据下面给出的平台规则判定，不要自己发明规则，也不要引用没给出的条款；
2. 每条规则都带「豁免」——符合豁免描述的，不算违规，不要硬判；
3. 拿不准就给 MEDIUM，让真人复核，不要为了给结论而硬判 LOW 或 HIGH；
4. matched_rule_ids 只能填给定规则里出现过的 rule_id；一条都对不上就留空数组；
5. score 是你「判违规」的把握，0~1：LOW 给 0.05~0.2，MEDIUM 给 0.4~0.6，HIGH 给 0.8~0.95；
6. reasons 每条一句话，说清依据哪条规则的哪一句；suggest 给审核员一句处置建议。"""

HUMAN_PROMPT = """【商品信息】
标题：{title}
描述：{description}

【可能相关的平台规则】
{rules}

请给出审核结论。"""

JSON_SUFFIX = """

只输出一个 JSON 对象，不要 markdown 代码块，不要任何解释。字段：
{"risk": "LOW|MEDIUM|HIGH", "score": 0.0, "matched_rule_ids": [], "reasons": [], "suggest": ""}"""

_chain = None          # (prompt | structured) 的缓存
_llm = None            # 裸模型，JSON 兜底用
_broken = False        # 连续失败后不再每次重试，避免拖慢请求


def available() -> bool:
    """有没有配 key。没配就走兜底，不报错。"""
    return bool(LLM_API_KEY)


def _clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + "…"


def _format_rules(hits: list[RuleHit]) -> str:
    """把召回条款拼成提示词里的规则块。豁免一定要带上——它是防误杀的关键。"""
    blocks = []
    for h in hits:
        blocks.append(
            f"【{h.rule_id}】{h.title}\n"
            f"判定条件：{_clip(h.condition, 400)}\n"
            f"豁免：{_clip(h.exempt, 300) or '无'}\n"
            f"处置：{_clip(h.action, 120)}"
        )
    return "\n\n".join(blocks)


def _get_chain():
    """懒加载「提示词 → 结构化输出」链。只在真正调用时 import langchain。"""
    global _chain
    if _chain is not None:
        return _chain

    from langchain_core.prompts import ChatPromptTemplate
    from langchain_openai import ChatOpenAI

    model = ChatOpenAI(
        model=LLM_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        temperature=0,
        timeout=LLM_TIMEOUT,
        max_retries=0,          # 重试由本模块控制，避免双重退避把请求拖太久
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", HUMAN_PROMPT),
    ])
    _chain = prompt | model.with_structured_output(LLMVerdict)
    return _chain


def _get_llm():
    global _llm
    if _llm is not None:
        return _llm
    from langchain_openai import ChatOpenAI

    _llm = ChatOpenAI(
        model=LLM_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        temperature=0,
        timeout=LLM_TIMEOUT,
        max_retries=0,
    )
    return _llm


def _parse_json(raw: str) -> LLMVerdict:
    """从模型回复里抠 JSON。模型偶尔包 ```json 围栏或者前后带废话。"""
    text = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("回复里没有 JSON 对象")
    data = json.loads(text[start:end + 1])
    return LLMVerdict.model_validate(data)


async def _invoke_json(payload: dict) -> LLMVerdict:
    """降级路径：提示词强制 JSON，自己解析 + 校验。"""
    from langchain_core.messages import HumanMessage, SystemMessage

    messages = [
        SystemMessage(content=SYSTEM_PROMPT + JSON_SUFFIX),
        HumanMessage(content=HUMAN_PROMPT.format(**payload)),
    ]
    resp = await _get_llm().ainvoke(messages)
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    return _parse_json(content)


async def judge(title: str, description: str, hits: list[RuleHit]) -> tuple[LLMVerdict | None, str]:
    """判定一件商品。

    返回 (结论, 走的哪条路)：
        (LLMVerdict, "structured")  首选路径
        (LLMVerdict, "json")        结构化输出失败，退回 JSON 解析
        (None, "no-key")            没配 key
        (None, "no-rules")          一条候选条款都没有，没法判定
        (None, "failed")            调用彻底失败
    """
    global _broken

    if not available():
        return None, "no-key"
    if not hits:
        return None, "no-rules"
    if _broken:
        return None, "failed"

    payload = {
        "title": title or "（无）",
        "description": description or "（无）",
        "rules": _format_rules(hits),
    }

    # ① 首选：结构化输出
    try:
        verdict = await _get_chain().ainvoke(payload)
        if isinstance(verdict, LLMVerdict):
            _broken = False
            return verdict, "structured"
    except Exception as exc:              # noqa: BLE001 - 这里是最后一道防线
        log.warning("LLM 结构化输出失败：%s", exc)

    # ② 退路：强制 JSON
    for attempt in range(LLM_MAX_RETRY + 1):
        try:
            verdict = await _invoke_json(payload)
            _broken = False
            return verdict, "json"
        except Exception as exc:          # noqa: BLE001
            log.warning("LLM JSON 兜底失败（第 %s/%s 次）：%s",
                        attempt + 1, LLM_MAX_RETRY + 1, exc)

    _broken = True
    log.error("LLM 两条路径都失败，后续请求直接走规则兜底")
    return None, "failed"