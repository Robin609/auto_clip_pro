"""分类剪辑 Skill 模块。"""

from .registry import create_skill
from .base import EditingSkill

__all__ = ["create_skill", "EditingSkill"]
