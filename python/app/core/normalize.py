"""文本归一化：把各种规避写法拉回「可比形态」。

用户在描述里规避关键词，无非这么几招（实测都是高频）：
    全角混排   Ｗ士刀 / 武 士 刀（全角空格）
    隐形字符   武\u200b士\u200b刀（零宽空格，肉眼看不见但能切断匹配）
    分隔伪装   武-士-刀、武*士*刀、武·士·刀
    拼音       wushidao、wsd
    大小写     iPhone / IPHONE

归一化做三件事：
    1. NFKC（全角→半角、兼容字符折叠）+ casefold（统一小写）
    2. 去掉零宽字符和所有标点/符号（中英文标点都跳），只留字母/数字/汉字
    3. 记下每个归一化字符在原文里的位置 —— 匹配命中后要能回指原文，
       还要靠它做「跨度检查」：命中区间在原文里跨得太远，说明是跨句拼接的误报

拼音变体不在这里处理（那是词表侧的事，见 services/blacklist.py）。
"""

import unicodedata

# 零宽、方向控制、软连字符：肉眼不可见，专门拿来切断关键词
_INVISIBLE = str.maketrans("", "", "\u200b\u200c\u200d\u2060\ufeff\u00ad"
                                 "\u200e\u200f\u202a\u202b\u202c\u202d\u202e")


def _keep(ch: str) -> bool:
    """只保留字母、数字、汉字；其余（空白、标点、符号、emoji）一律跳过。"""
    if ch.isspace():
        return False
    if ch.isalnum():
        return True
    return "\u4e00" <= ch <= "\u9fff" or "\u3400" <= ch <= "\u4dbf"


def normalize(text: str) -> tuple[str, list[int]]:
    """返回 (归一化文本, 每个字符对应的原文下标)。

    index 是「归一化后第 i 个字符来自原文第几个字符」，长度不一也正常——
    NFKC 会把个别兼容字符折成一个或多个字符，这里都映射回原字符下标。
    """
    if not text:
        return "", []

    text = text.translate(_INVISIBLE)
    out: list[str] = []
    pos: list[int] = []
    for i, ch in enumerate(text):
        for c in unicodedata.normalize("NFKC", ch).casefold():
            if not _keep(c):
                continue
            out.append(c)
            pos.append(i)
    return "".join(out), pos


def span_in_original(pos: list[int], start: int, end: int) -> int:
    """归一化区间 [start, end) 在原文里跨了多少个字符（含被跳过的分隔符）。

    用来分辨「武-士-刀」这种正常伪装（跨度 5，命中 3 字）和
    「……买了把刀。另外，士……刀」这种跨句误拼（跨度几十）。
    """
    if not pos or end <= start:
        return 0
    return pos[end - 1] - pos[start] + 1


# 跨度容忍倍数：命中 3 字，原文跨度超过 3*3=9 字就认为不是同一个词被拆开写的
SPAN_RATIO = 3.0


def looks_fragmented(pos: list[int], start: int, end: int) -> bool:
    """命中的这段文字是不是被拆得太散了（多半是跨句拼接出来的假命中）。"""
    matched = end - start
    if matched <= 0:
        return True
    return span_in_original(pos, start, end) > matched * SPAN_RATIO