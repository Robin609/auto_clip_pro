"""Skill 注册表和工厂函数。"""

from typing import Optional

from .base import EditingSkill
from .pro_match import ProMatchSkill
from .streamer import StreamerLiveSkill
from .hot_event import HotEventSkill


class DefaultSkill(EditingSkill):
    """默认剪辑策略（无特定分类时使用）。"""

    skill_id = "default"

    @property
    def display_name(self) -> str:
        return "默认"


# 分类字符串 -> Skill 类的映射
SKILL_REGISTRY: dict[str, type[EditingSkill]] = {
    "entertainment_pro_match": ProMatchSkill,
    "entertainment_streamer": StreamerLiveSkill,
    "entertainment_hot_event": HotEventSkill,
    # 别名映射
    "pro_match": ProMatchSkill,
    "streamer": StreamerLiveSkill,
    "hot_event": HotEventSkill,
    "esports": ProMatchSkill,
    "entertainment": StreamerLiveSkill,
}


def create_skill(video_category: Optional[str] = None) -> EditingSkill:
    """根据视频分类创建对应的 Skill 实例。

    Args:
        video_category: 视频分类字符串，如 'entertainment_pro_match'

    Returns:
        对应的 EditingSkill 实例，未匹配时返回 DefaultSkill
    """
    if not video_category:
        return DefaultSkill()

    # 精确匹配
    skill_cls = SKILL_REGISTRY.get(video_category)
    if skill_cls:
        return skill_cls()

    # 前缀匹配（如 'entertainment_pro_match_extra' → 'entertainment_pro_match'）
    for key, cls in SKILL_REGISTRY.items():
        if video_category.startswith(key):
            return cls()

    return DefaultSkill()
