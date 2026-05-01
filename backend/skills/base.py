"""分类剪辑 Skill 基类。

每个视频分类对应一个 EditingSkill 子类，提供该分类专属的剪辑策略参数。
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Set


class EditingSkill(ABC):
    """分类剪辑策略基类。

    子类通过重写各个方法来定义特定分类的剪辑风格。
    所有方法都有合理的默认值，子类只需重写需要定制的方法。
    """

    # ---- 身份标识 ----

    @property
    @abstractmethod
    def skill_id(self) -> str:
        """Skill 唯一标识符，如 'entertainment_pro_match'。"""

    @property
    def display_name(self) -> str:
        """用于日志和前端显示的名称。"""
        return self.skill_id

    # ---- Prompt 文件 ----

    def get_prompt_files(self) -> Dict[str, Path]:
        """返回该分类的 prompt 文件路径字典。

        默认使用 shared_config 中的全局 prompt。
        子类可重写以使用分类专属 prompt 目录。
        """
        from ..core.shared_config import PROMPT_FILES
        return dict(PROMPT_FILES)

    # ---- Step 2: Timeline（时间线提取）----

    def get_timeline_instruction(self) -> str:
        """附加到 timeline prompt 的分类专属指令。

        返回空字符串表示不附加额外指令。
        """
        return ""

    # ---- Step 3: Scoring（评分与筛选）----

    def get_scoring_instruction(self) -> str:
        """附加到 scoring prompt 的分类专属指令。"""
        return ""

    def get_reaction_keywords(self) -> Dict[str, float]:
        """反应关键词及其权重，用于检测高反应时刻。

        返回 {关键词: 权重} 字典，权重范围 0.0-1.0。
        """
        return {}

    def get_payoff_keywords(self) -> List[str]:
        """高潮/回报关键词，用于检测精彩瞬间。"""
        return []

    def get_rejectable_event_types(self) -> Set[str]:
        """应被拒绝的事件类型集合。

        这些类型的事件在评分时会被降低优先级。
        """
        return set()

    def get_min_score_threshold(self) -> float:
        """最低评分阈值，低于此分数的片段将被过滤。"""
        return 0.7

    def get_default_template_type(self) -> str:
        """默认模板类型。

        - "reaction_first": 反应前置模式（先放反应再回放）
        - "direct": 直接播放模式（不做重排）
        """
        return "reaction_first"

    def calculate_watchability_bonus(self, clip: Dict) -> float:
        """计算可看性额外加分。

        子类可重写以添加特定分类的加分逻辑。
        返回 -1.0 到 1.0 之间的值。
        """
        return 0.0

    # ---- Step 5: Clustering（聚类）----

    def get_theme_keywords(self) -> Dict[str, List[str]]:
        """主题聚类关键词。

        返回 {主题名: [关键词列表]} 字典。
        用于在 LLM 聚类前进行预分组。
        """
        return {}

    # ---- Step 6: Video（视频裁剪）----

    def get_preroll_seconds(self) -> float:
        """片段前置缓冲秒数。

        在片段起点之前额外保留的时间，用于提供上下文。
        """
        return 8.0

    def get_postroll_seconds(self) -> float:
        """片段后置缓冲秒数。

        在片段终点之后额外保留的时间。
        """
        return 5.0

    def get_max_clip_duration(self) -> Optional[float]:
        """单个片段最大时长（秒），None 表示不限制。"""
        return None

    # ---- Step 7: Enhance（增强与发布）----

    def get_keyword_tags(self) -> Dict[str, str]:
        """关键词 -> 发布标签的映射。

        用于从片段内容中提取发布标签。
        """
        return {}

    def get_reaction_first_keywords(self) -> Dict[str, float]:
        """反应前置检测关键词及其默认分数。

        用于在字幕中检测强反应时刻。
        """
        return {}

    def get_reaction_hook_texts(self) -> List[str]:
        """反应前置钩子的备选文案。

        当无法从字幕中提取钩子文本时，从这些备选项中选择。
        """
        return ["精彩高光"]

    def get_publish_tags(self, title: str) -> List[str]:
        """根据标题生成发布标签。

        Args:
            title: 片段标题

        Returns:
            标签列表，如 ["电竞", "高光"]
        """
        return []

    def get_publish_description_suffix(self, title: str) -> str:
        """生成发布描述的后缀部分。

        通常包含 #话题标签。
        """
        return ""

    def get_cover_badge_text(self, event_type: str) -> Optional[str]:
        """封面图上的徽章文本。

        Args:
            event_type: 检测到的事件类型

        Returns:
            徽章文本，如 "反应前置 / ACE"，返回 None 表示不显示徽章
        """
        return None

    def get_subtitle_highlight_style(self) -> Dict[str, str]:
        """字幕高亮样式配置。

        Returns:
            包含颜色、字号等样式信息的字典
        """
        return {
            "color": "#3EECFF",
            "font_size": 64,
        }
