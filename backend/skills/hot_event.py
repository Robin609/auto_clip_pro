"""热点事件剪辑 Skill。

适用于病毒传播/热点事件的剪辑风格：
- 聚焦"名场面"，高传播性
- 灵活片段长度，保留完整叙事
- 强调分享价值
"""

from typing import Dict, List, Optional, Set

from .base import EditingSkill


class HotEventSkill(EditingSkill):
    """热点事件视频剪辑策略。"""

    skill_id = "entertainment_hot_event"

    @property
    def display_name(self) -> str:
        return "热点事件"

    # ---- Step 3: Scoring ----

    def get_scoring_instruction(self) -> str:
        return """
【热点事件评分增强要求】
如果片段来自热点事件/病毒传播内容，请关注以下维度：
1. "名场面"潜力 - 这个片段是否会被观众截图/转发？
2. 情绪共鸣 - 是否能引发观众的强烈情绪反应？
3. 信息密度 - 短时间内是否包含高密度有价值信息？
final_score 要考虑"这个片段是否值得被单独分享"。
仍然必须输出与输入数量一致的 JSON 数组，并保留 final_score、recommend_reason。
"""

    def get_reaction_keywords(self) -> Dict[str, float]:
        return {
            "天哪": 0.85, "震惊": 0.88, "不可思议": 0.86,
            "反转": 0.90, "没想到": 0.78, "居然": 0.80,
            "绝了": 0.82, "炸裂": 0.88, "离谱": 0.80,
            "突破": 0.75, "首次": 0.78, "独家": 0.85,
        }

    def get_payoff_keywords(self) -> List[str]:
        return [
            "反转", "震惊", "天哪", "炸裂", "绝了",
            "首次", "独家", "突破", "官宣", "确认",
        ]

    def get_rejectable_event_types(self) -> Set[str]:
        return {"filler", "padding"}

    def get_min_score_threshold(self) -> float:
        return 0.72

    def get_default_template_type(self) -> str:
        return "direct"

    # ---- Step 6: Video ----

    def get_preroll_seconds(self) -> float:
        return 10.0

    def get_postroll_seconds(self) -> float:
        return 6.0

    def get_max_clip_duration(self) -> Optional[float]:
        return None  # 不限制，保留完整叙事

    # ---- Step 7: Enhance ----

    def get_reaction_first_keywords(self) -> Dict[str, float]:
        return {
            "天哪": 0.90, "震惊": 0.92, "不可思议": 0.88,
            "反转": 0.95, "炸裂": 0.90,
        }

    def get_reaction_hook_texts(self) -> List[str]:
        return [
            "先看反应",
            "这一幕太震撼",
            "名场面回顾",
        ]

    def get_publish_tags(self, title: str) -> List[str]:
        return ["热点", "名场面"]

    def get_publish_description_suffix(self, title: str) -> str:
        return f" {title} #热点 #名场面"

    def get_cover_badge_text(self, event_type: str) -> Optional[str]:
        return "名场面"
