"""文案优化（Step 16 / P4）：口语描述 → 规范文案，**流式**输出。

三条产品底线（都写进提示词了）：
    1. **不许编造** —— 用户没说的信息一个字都不能补。写了「九成新」就不能自己加「无划痕」；
    2. **不覆盖原文** —— 这一层只管生成，替换与否由前端和用户决定；
    3. **不注水** —— 长度控制在原文 1.5 倍以内，二手文案要的是信息密度，不是字数。

为什么用流式：
    LLM 生成 100 字要 4~5 秒。非流式的话用户点完按钮得干等 5 秒，会以为没反应。
    流式 0.3 秒就开始出字，用户能看见「它在写了」，等待感完全不同。

为什么单独一个模块而不是塞进 llm.py：
    llm.py 是「结构化判定」（要 JSON、要 Pydantic 校验），这里是「自由文本生成」（要流）。
    两者共用的只有 ChatOpenAI 这个客户端，硬合在一起会让 llm.py 越来越杂。
"""

import logging
from collections.abc import AsyncIterator

from app.core.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT

log = logging.getLogger("market.describe")

SYSTEM_PROMPT = """你是二手交易平台的商品文案整理助手。

用户会给你「商品标题」和一段口语化的「原始描述」，你负责把它整理成规范的二手商品文案。

硬性要求：
1. 只能基于用户提供的信息整理，**绝对不许补充用户没说的事实**。用户没提「无划痕」就不能写「成色完美」，没提「配件齐全」就不能写「配件齐全」；
2. 拿不准的地方宁可不写，也不要猜；
3. 语气客观平实，像一个认真发闲置的普通卖家。不要营销腔，不要感叹号连用，不要「限时」「秒杀」这类词；
4. 分成 2~4 个短段落，段落之间空一行。不要用 markdown 标题、不要用列表符号、不要编号；
5. 总长度控制在原始描述的 1.5 倍以内，不许为了凑字注水；
6. 直接输出整理好的文案正文，不要任何前言、解释、引号或「以下是为您生成的文案」这类话。"""

HUMAN_PROMPT = """【商品标题】
{title}

【原始描述】
{raw}

请输出整理后的文案。"""

_llm = None


def available() -> bool:
    """有没有配 key。没配就由路由层返回 503，前端显示「AI 暂不可用」。"""
    return bool(LLM_API_KEY)


def _get_llm():
    global _llm
    if _llm is not None:
        return _llm

    from langchain_openai import ChatOpenAI

    _llm = ChatOpenAI(
        model=LLM_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        temperature=0.6,      # 文案要有点人味，不能像审核那样死板地用 0
        timeout=LLM_TIMEOUT,
        max_retries=0,        # 流式失败重试会让用户看到重复的前半段，宁可让他重点一次
    )
    return _llm


async def stream(title: str, raw: str | None) -> AsyncIterator[str]:
    """流式生成文案，一块一块 yield 出去。

    只 yield 文本增量，不做任何拼接——拼接是调用方的事。
    模型返回空 content 的 chunk（比如只有 role 信息的第一个包）直接跳过，
    否则前端会收到一堆空 delta。
    """
    from langchain_core.messages import HumanMessage, SystemMessage

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=HUMAN_PROMPT.format(
            title=(title or "").strip(),
            raw=(raw or "").strip() or "（用户没有写描述，只能根据标题来写，不要编造细节）",
        )),
    ]

    llm = _get_llm()
    count = 0
    async for chunk in llm.astream(messages):
        text = chunk.content
        # content 可能是 str，也可能在某些实现下是 list（多模态消息块）
        if isinstance(text, list):
            text = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in text
            )
        if not text:
            continue
        count += 1
        yield text

    log.info("文案生成完成：title=%s 分块=%s", (title or "")[:20], count)