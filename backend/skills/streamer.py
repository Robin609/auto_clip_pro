"""主播直播剪辑 Skill。

适用于主播直播回放的剪辑风格：
- 偏 personality 和互动感
- 中等片段，保留趣味上下文
- 轻松的钩子文案
"""

from typing import Dict, List, Optional, Set

from .base import EditingSkill


class StreamerLiveSkill(EditingSkill):
    """主播直播视频剪辑策略。"""

    skill_id = "entertainment_streamer"

    @property
    def display_name(self) -> str:
        return "主播直播"

    # ---- Step 3: Scoring ----

    def get_scoring_instruction(self) -> str:
        return """
【直播内容评分增强要求】
如果片段来自主播直播，请关注以下维度：
1. 主播的情绪爆发点（笑声、惊讶、愤怒等强烈情绪）
2. 有趣的互动/名场面（与弹幕、嘉宾的互动）
3. 有梗的瞬间（可能成为名梗的内容）
final_score 要综合考虑"情绪强度"和"观众是否愿意分享"。
仍然必须输出与输入数量一致的 JSON 数组，并保留 final_score、recommend_reason。
"""

    def get_reaction_keywords(self) -> Dict[str, float]:
        return {
            "哈哈哈": 0.82, "笑死": 0.85, "卧槽": 0.80,
            "牛逼": 0.78, "太离谱": 0.84, "破防": 0.80,
            "绷不住": 0.82, "绝了": 0.76, "离谱": 0.78,
            "名场面": 0.90, "名场面！": 0.92,
            "来了来了": 0.72, "冲": 0.70,
        }

    def get_payoff_keywords(self) -> List[str]:
        return [
            "哈哈哈", "笑死", "牛逼", "绝了", "离谱",
            "名场面", "破防", "赢", "翻", "拿下",
        ]

    def get_rejectable_event_types(self) -> Set[str]:
        return {"filler", "idle", "transition"}

    def get_min_score_threshold(self) -> float:
        return 0.68

    def get_default_template_type(self) -> str:
        return "reaction_first"

    # ---- Step 6: Video ----

    def get_preroll_seconds(self) -> float:
        return 8.0

    def get_postroll_seconds(self) -> float:
        return 5.0

    def get_max_clip_duration(self) -> Optional[float]:
        return 120.0

    # ---- Step 7: Enhance ----

    def get_reaction_first_keywords(self) -> Dict[str, float]:
        return {
            "哈哈哈": 0.88, "笑死": 0.90, "卧槽": 0.85,
            "牛逼": 0.82, "太离谱": 0.88, "破防": 0.85,
            "绷不住": 0.87, "名场面": 0.95,
        }

    def get_reaction_hook_texts(self) -> List[str]:
        return [
            "先笑为敬",
            "前方高能",
            "主播直接绷不住了",
        ]

    def get_publish_tags(self, title: str) -> List[str]:
        return ["直播高光", "名场面"]

    def get_publish_description_suffix(self, title: str) -> str:
        return f" {title} #直播高光 #名场面"

    def get_cover_badge_text(self, event_type: str) -> Optional[str]:
        return "高能时刻"
