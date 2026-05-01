"""
违禁语过滤器
用于过滤 LLM 生成的文本和字幕中的违禁语
"""

import re
from typing import List

# 违禁词列表 - 按长度降序排列，优先匹配更长的词
BANNED_WORDS: List[str] = [
    # 4字
    "草泥马", "他妈的",
    # 3字
    "装逼犯", "傻逼吧",
    # 2字
    "妈的", "卧槽", "我操", "操你", "傻逼", "装逼",
    "牛逼", "扯淡", "放屁", "干你", "妈逼", "鸡巴",
    "妈逼", "草拟", "尼玛", "特么", "狗屁", "滚蛋",
    "妈的", "靠北", "靠夭", "白痴", "废物", "贱人",
    "混蛋", "王八", "龟头", "婊子", "拉基", "垃圾",
    # 英文
    "fuck", "shit", "damn", "bitch", "asshole",
    "crap", "dick", "piss",
]

# 编译正则（按长度降序匹配，避免部分匹配问题）
_sorted_words = sorted(set(BANNED_WORDS), key=len, reverse=True)
_PROFANITY_PATTERN = re.compile(
    "|".join(re.escape(w) for w in _sorted_words),
    re.IGNORECASE
)


def filter_text(text: str, replacement: str = "***") -> str:
    """
    过滤文本中的违禁语，替换为指定字符

    Args:
        text: 原始文本
        replacement: 替换字符串，默认为 ***

    Returns:
        过滤后的文本
    """
    if not text:
        return text
    return _PROFANITY_PATTERN.sub(replacement, text)


def beep_text(text: str) -> str:
    """
    将字幕中的违禁语替换为等长的"哔"字符

    例如:
        "妈的" → "哔哔"
        "他妈的" → "哔哔哔"
        "fuck" → "哔哔哔哔"

    Args:
        text: 原始文本

    Returns:
        替换后的文本
    """
    if not text:
        return text

    def _replace_match(m):
        return "哔" * len(m.group(0))

    return _PROFANITY_PATTERN.sub(_replace_match, text)


def contains_profanity(text: str) -> bool:
    """检查文本是否包含违禁语"""
    if not text:
        return False
    return bool(_PROFANITY_PATTERN.search(text))
