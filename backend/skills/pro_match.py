"""职业比赛剪辑 Skill。

适用于电竞职业赛事（如 VCT、LPL 等）的剪辑风格：
- 强反应前置，快节奏
- 短片段，强调操作高光
- 电竞专属关键词和评分策略
"""

from typing import Dict, List, Optional, Set

from .base import EditingSkill


class ProMatchSkill(EditingSkill):
    """职业比赛视频剪辑策略。"""

    skill_id = "entertainment_pro_match"

    @property
    def display_name(self) -> str:
        return "职业比赛"

    # ---- Step 3: Scoring ----

    def get_scoring_instruction(self) -> str:
        return """
【电竞质量评分增强要求】
如果片段来自电竞/游戏比赛，请额外判断它是否像一个完整短视频片段，而不是只判断话题是否有趣。
每个结果尽量补充：event_type、has_setup、has_conflict、has_payoff、watchability_score、reject_reason。
final_score 要综合"有开头、有过程、有结果"，缺少结果或只有闲聊时必须降分。
仍然必须输出与输入数量一致的 JSON 数组，并保留 final_score、recommend_reason。
"""

    def get_reaction_keywords(self) -> Dict[str, float]:
        return {
            "ACE": 0.95, "ace": 0.95, "王牌": 0.95,
            "哇": 0.78, "太完美": 0.92, "这都能": 0.9,
            "恐怖如斯": 0.86, "炸": 0.82, "漂亮": 0.76,
            "极限": 0.78, "关键": 0.72, "没想到": 0.7,
            "回放": 0.7, "回顾": 0.7,
        }

    def get_payoff_keywords(self) -> List[str]:
        return [
            "ACE", "ace", "王牌", "拿下", "翻", "赢",
            "击败", "淘汰", "回合", "比分", "MVP", "太完美",
        ]

    def get_rejectable_event_types(self) -> Set[str]:
        return {"analysis", "banter", "filler"}

    def get_min_score_threshold(self) -> float:
        return 0.65

    def get_default_template_type(self) -> str:
        return "reaction_first"

    def calculate_watchability_bonus(self, clip: Dict) -> float:
        """电竞专属加分逻辑。"""
        text = str(clip.get("text", "")) + str(clip.get("title", ""))
        bonus = 0.0

        # ACE/五杀
        if any(k in text for k in ["ACE", "ace", "五杀", "团灭"]):
            bonus += 0.18
        # 多杀
        elif any(k in text for k in ["三杀", "四杀", "双杀", "多杀", "连杀"]):
            bonus += 0.12
        # 残局
        elif any(k in text for k in ["残局", "1v", "1V", "极限", "反杀"]):
            bonus += 0.14
        # 翻盘
        elif any(k in text for k in ["翻盘", "逆转", "反超", "扳回"]):
            bonus += 0.12

        return min(bonus, 0.20)

    # ---- Step 2: Timeline ----

    def get_timeline_instruction(self) -> str:
        return """
【电竞切片增强要求】
如果内容是电竞、游戏比赛或赛事解说，不要只按字幕话题切片。请优先按"比赛事件"定位片段：
1. 回合开始、攻防展开、转点、下包/拆包、残局、首杀、多杀、ACE、暂停、赛点、比分反超、解说明显高亢。
2. 每个片段应该包含一个完整事件，尽量保留事件前的准备/铺垫（1-2回合）和事件后的反应。
3. 解说提到关键角色名时（如选手ID），优先保留含该选手操作的部分。
"""

    # ---- Step 6: Video ----

    def get_preroll_seconds(self) -> float:
        return 6.0

    def get_postroll_seconds(self) -> float:
        return 4.0

    def get_max_clip_duration(self) -> Optional[float]:
        return 90.0

    # ---- Step 7: Enhance ----

    def get_keyword_tags(self) -> Dict[str, str]:
        return {
            "ACE": "ACE", "残局": "残局", "翻盘": "翻盘",
            "多杀": "多杀", "暂停": "暂停", "赛点": "赛点",
            "经济局": "经济局",
        }

    def get_reaction_first_keywords(self) -> Dict[str, float]:
        return {
            "ACE": 1.0, "ace": 1.0, "王牌": 1.0,
            "太完美": 0.95, "这都能": 0.92, "恐怖如斯": 0.88,
            "哇": 0.82, "炸": 0.82, "漂亮": 0.78,
            "极限": 0.76, "关键": 0.72, "没想到": 0.72,
            "回放": 0.7, "回顾": 0.7,
        }

    def get_reaction_hook_texts(self) -> List[str]:
        return [
            "先看反应，再看发生了什么",
            "这波解说直接炸了",
            "前方高能，马上回放",
        ]

    def get_publish_tags(self, title: str) -> List[str]:
        return ["VCTCN", "无畏契约", "电竞高光"]

    def get_publish_description_suffix(self, title: str) -> str:
        return f" {title} #无畏契约 #VCTCN"

    def get_cover_badge_text(self, event_type: str) -> Optional[str]:
        if event_type and event_type != "analysis":
            return f"反应前置 / {event_type}"
        return None
