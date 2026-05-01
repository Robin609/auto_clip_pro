"""
Step 3: 内容评分 - 对每个话题进行质量评分，筛选出高质量内容
"""
import json
import logging
import re
from typing import List, Dict, Any, Optional
from pathlib import Path
from collections import defaultdict

# 导入依赖
from ..utils.llm_client import LLMClient
from ..utils.text_processor import TextProcessor
from ..core.shared_config import PROMPT_FILES, METADATA_DIR, MIN_SCORE_THRESHOLD

logger = logging.getLogger(__name__)

ESPORTS_KEYWORDS = {
    "ace": ["ace", "ACE", "五杀", "团灭"],
    "multi_kill": ["三杀", "四杀", "双杀", "多杀", "连杀"],
    "clutch": ["残局", "一打", "1v", "1V", "极限", "反杀"],
    "first_blood": ["首杀", "一血", "先手"],
    "comeback": ["翻盘", "逆转", "反超", "扳回", "追回"],
    "timeout": ["暂停", "叫停", "打停"],
    "match_point": ["赛点", "局点", "图点", "关键局"],
    "economy": ["经济局", "混起", "ECO", "eco", "起枪", "存钱"],
    "hype": ["炸了", "杀疯", "天秀", "太夸张", "不可思议", "漂亮", "精彩"],
}

REJECTABLE_EVENT_TYPES = {"analysis", "banter", "filler"}

REACTION_KEYWORDS = {
    "ACE": 0.95,
    "ace": 0.95,
    "王牌": 0.95,
    "哇": 0.78,
    "太完美": 0.92,
    "这都能": 0.9,
    "恐怖如斯": 0.86,
    "炸": 0.82,
    "漂亮": 0.76,
    "极限": 0.78,
    "关键": 0.72,
    "没想到": 0.7,
    "回放": 0.7,
    "回顾": 0.7,
}

PAYOFF_KEYWORDS = [
    "ACE", "ace", "王牌", "拿下", "翻", "赢", "击败", "淘汰", "回合", "比分", "MVP", "太完美"
]

ESPORTS_SCORING_INSTRUCTION = """

【电竞质量评分增强要求】
如果片段来自电竞/游戏比赛，请额外判断它是否像一个完整短视频片段，而不是只判断话题是否有趣。
每个结果尽量补充：event_type、has_setup、has_conflict、has_payoff、watchability_score、reject_reason。
final_score 要综合“有开头、有过程、有结果”，缺少结果或只有闲聊时必须降分。
仍然必须输出与输入数量一致的 JSON 数组，并保留 final_score、recommend_reason。
"""

class ClipScorer:
    """内容评分器"""
    
    def __init__(self, prompt_files: Dict = None, skill=None):
        self.llm_client = LLMClient()
        self.text_processor = TextProcessor()
        self.skill = skill

        # 加载提示词
        if skill:
            prompt_files_to_use = skill.get_prompt_files()
        elif prompt_files is not None:
            prompt_files_to_use = prompt_files
        else:
            prompt_files_to_use = PROMPT_FILES
        with open(prompt_files_to_use['recommendation'], 'r', encoding='utf-8') as f:
            self.recommendation_prompt = f.read()

        # 附加分类专属评分指令
        if skill:
            skill_instruction = skill.get_scoring_instruction()
            if skill_instruction:
                self.recommendation_prompt += "\n" + skill_instruction
        else:
            self.recommendation_prompt += ESPORTS_SCORING_INSTRUCTION
    
    def score_clips(self, timeline_data: List[Dict]) -> List[Dict]:
        """
        为切片评分 (新版：按块批量处理，并使用LLM进行综合评估)
        """
        if not timeline_data:
            logger.warning("时间线数据为空，无法评分")
            return []
            
        logger.info(f"开始为 {len(timeline_data)} 个切片进行批量评分...")
        
        # 1. 按 chunk_index 对所有 timeline 数据进行分组
        timeline_by_chunk = defaultdict(list)
        for item in timeline_data:
            chunk_index = item.get('chunk_index')
            if chunk_index is not None:
                timeline_by_chunk[chunk_index].append(item)
            else:
                logger.warning(f"  > 话题 '{item.get('outline', '未知')}' 缺少 chunk_index，将被跳过。")
        
        all_scored_clips = []
        # 2. 遍历每个块，批量处理其中的所有话题
        for chunk_index, chunk_items in timeline_by_chunk.items():
            logger.info(f"处理块 {chunk_index}，其中包含 {len(chunk_items)} 个话题...")
            try:
                # 3. 使用LLM进行批量评估
                scored_chunk_items = self._get_llm_evaluation(chunk_items)
                
                if scored_chunk_items:
                    all_scored_clips.extend(scored_chunk_items)
                else:
                    logger.warning(f"块 {chunk_index} 的LLM评估返回为空，跳过。")

            except Exception as e:
                logger.error(f"  > 处理块 {chunk_index} 进行评分时出错: {str(e)}")
                continue

        # 4. 按最终得分对所有结果进行排序
        if all_scored_clips:
            all_scored_clips.sort(key=lambda x: x.get('final_score', 0), reverse=True)
            # 保持Step 2分配的固定ID，不再重新分配
            logger.info("按评分排序完成，保持原有固定ID不变")
            
            # 最终按ID排序，确保时间顺序的一致性
            all_scored_clips.sort(key=lambda x: int(x.get('id', 0)))
            logger.info("按ID排序完成，保持时间顺序")
                
        logger.info("所有切片评分完成")
        return all_scored_clips
    
    def _get_llm_evaluation(self, clips: List[Dict]) -> List[Dict]:
        """
        使用LLM进行批量评估，为每个clip添加 final_score 和 recommend_reason
        """
        try:
            # 输入给LLM的数据不需要包含所有字段，只给必要的
            input_for_llm = [
                {
                    "outline": clip.get('outline'), 
                    "content": clip.get('content'),
                    "start_time": clip.get('start_time'),
                    "end_time": clip.get('end_time'),
                } for clip in clips
            ]
            
            response = self.llm_client.call_with_retry(self.recommendation_prompt, input_for_llm)
            parsed_list = self.llm_client.parse_json_response(response)
            
            if not isinstance(parsed_list, list) or len(parsed_list) != len(clips):
                logger.error(f"LLM返回的评分结果数量与输入不匹配。输入: {len(clips)}, 输出: {len(parsed_list)}")
                return []
                
            # 将评分结果合并回原始的clips数据
            for original_clip, llm_result in zip(clips, parsed_list):
                score = llm_result.get('final_score')
                reason = llm_result.get('recommend_reason')
                
                if score is None or reason is None:
                    logger.warning(f"LLM返回的某个结果缺少score或reason: {llm_result}")
                    original_clip['final_score'] = 0.0
                    original_clip['recommend_reason'] = "评估失败"
                else:
                    original_clip['final_score'] = round(float(score), 2)
                    original_clip['recommend_reason'] = reason
                    # 过滤违禁语
                    from ...utils.profanity_filter import filter_text
                    original_clip['recommend_reason'] = filter_text(reason)
                    for key in [
                        'event_type',
                        'has_setup',
                        'has_conflict',
                        'has_payoff',
                        'watchability_score',
                        'reject_reason',
                        'hook_start_time',
                        'hook_end_time',
                        'story_start_time',
                        'story_end_time',
                        'peak_time',
                        'hook_text',
                        'hook_strength',
                        'story_clarity',
                        'payoff_strength',
                        'template_type',
                    ]:
                        if key in llm_result:
                            original_clip[key] = llm_result[key]
                    # 过滤 hook_text 中的违禁语
                    if 'hook_text' in original_clip and original_clip['hook_text']:
                        original_clip['hook_text'] = filter_text(original_clip['hook_text'])
                    self._apply_watchability_gate(original_clip)
                    # 安全地获取outline标题用于日志显示
                    outline = original_clip.get('outline', {})
                    if isinstance(outline, dict):
                        title = outline.get('title', '未知标题')
                    else:
                        title = str(outline)
                    logger.info(f"  > 评分成功: {title[:20]}... [分数: {score}]")

            return clips

        except Exception as e:
            logger.error(f"LLM批量评估失败: {e}")
            # 如果批量失败，为所有clips标记为失败
            for clip in clips:
                clip['final_score'] = 0.0
                clip['recommend_reason'] = "批量评估失败"
            return clips

    def _detect_esports_event_type(self, clip: Dict) -> str:
        text_parts = [
            str(clip.get('outline', '')),
            str(clip.get('content', '')),
            str(clip.get('recommend_reason', '')),
        ]
        text = " ".join(text_parts)
        if self.skill:
            # 使用 skill 的关键词标签来检测事件类型
            for tag, keywords in self.skill.get_keyword_tags().items():
                if any(kw in text for kw in keywords if isinstance(keywords, list)):
                    return tag
        else:
            for event_type, keywords in ESPORTS_KEYWORDS.items():
                if any(keyword in text for keyword in keywords):
                    return event_type
        return str(clip.get('event_type') or 'analysis')

    def _duration_seconds(self, clip: Dict) -> float:
        try:
            return self.text_processor.time_to_seconds(clip.get('end_time')) - self.text_processor.time_to_seconds(clip.get('start_time'))
        except Exception:
            return 0.0

    def _clip_text(self, clip: Dict) -> str:
        content = clip.get('content', '')
        if isinstance(content, list):
            content = " ".join(str(item) for item in content)
        return " ".join([
            str(clip.get('outline', '')),
            str(content),
            str(clip.get('recommend_reason', '')),
        ])

    def _detect_hook_strength(self, clip: Dict) -> float:
        text = self._clip_text(clip)
        detected = 0.0
        reaction_kw = self.skill.get_reaction_keywords() if self.skill else REACTION_KEYWORDS
        for keyword, weight in reaction_kw.items():
            if keyword in text:
                detected = max(detected, weight)
        try:
            detected = max(detected, float(clip.get('hook_strength') or 0))
        except (TypeError, ValueError):
            pass
        return max(0.0, min(1.0, round(detected, 2)))

    def _detect_payoff_strength(self, clip: Dict) -> float:
        text = self._clip_text(clip)
        payoff_kw = self.skill.get_payoff_keywords() if self.skill else PAYOFF_KEYWORDS
        payoff_hits = sum(1 for keyword in payoff_kw if keyword in text)
        detected = min(1.0, 0.45 + payoff_hits * 0.12) if payoff_hits else 0.45
        if clip.get('has_payoff'):
            detected = max(detected, 0.72)
        try:
            detected = max(detected, float(clip.get('payoff_strength') or 0))
        except (TypeError, ValueError):
            pass
        return max(0.0, min(1.0, round(detected, 2)))

    def _apply_watchability_gate(self, clip: Dict) -> None:
        duration = self._duration_seconds(clip)
        event_type = self._detect_esports_event_type(clip)
        clip['event_type'] = event_type

        rejectable = self.skill.get_rejectable_event_types() if self.skill else REJECTABLE_EVENT_TYPES

        has_setup = bool(clip.get('has_setup', duration >= 20))
        has_conflict = bool(clip.get('has_conflict', event_type not in rejectable))
        has_payoff = bool(clip.get('has_payoff', duration >= 25 and event_type not in rejectable))
        watchability = clip.get('watchability_score')
        try:
            watchability = float(watchability)
        except (TypeError, ValueError):
            watchability = 0.55

        # 分类专属可看性加分
        if self.skill:
            watchability += self.skill.calculate_watchability_bonus(clip)
        else:
            if event_type in {'ace', 'multi_kill', 'clutch', 'comeback', 'match_point'}:
                watchability += 0.18
                has_conflict = True
                has_payoff = True
            elif event_type in {'timeout', 'economy', 'first_blood', 'hype'}:
                watchability += 0.1

        if duration < 15:
            watchability -= 0.25
        elif duration > 600:
            watchability -= 0.12

        hook_strength = self._detect_hook_strength(clip)
        payoff_strength = self._detect_payoff_strength(clip)
        story_clarity = 0.35
        if has_setup:
            story_clarity += 0.22
        if has_conflict:
            story_clarity += 0.22
        if duration >= 20:
            story_clarity += 0.12
        if duration >= 45:
            story_clarity += 0.08
        story_clarity = max(0.0, min(1.0, round(float(clip.get('story_clarity') or story_clarity), 2)))

        structure_bonus = sum([has_setup, has_conflict, has_payoff]) / 3
        watchability = max(0.0, min(1.0, round((watchability + structure_bonus) / 2, 2)))
        base_score = float(clip.get('final_score', 0) or 0)
        retention_score = round((hook_strength * 0.4) + (story_clarity * 0.3) + (payoff_strength * 0.3), 2)
        adjusted_score = round((base_score * 0.58) + (watchability * 0.24) + (retention_score * 0.18), 2)

        reject_reason = clip.get('reject_reason')
        if duration < 10:
            reject_reason = reject_reason or "片段太短，缺少上下文"
        elif not has_conflict and event_type in rejectable:
            reject_reason = reject_reason or "偏闲聊/复盘，缺少明确比赛冲突"
        elif not has_payoff and watchability < 0.62:
            reject_reason = reject_reason or "缺少明确结果，观众不容易看懂"

        if reject_reason:
            adjusted_score = min(adjusted_score, 0.68)

        clip['has_setup'] = has_setup
        clip['has_conflict'] = has_conflict
        clip['has_payoff'] = has_payoff
        clip['watchability_score'] = watchability
        clip['reject_reason'] = reject_reason
        default_template = self.skill.get_default_template_type() if self.skill else 'reaction_first'
        clip['template_type'] = clip.get('template_type') or default_template
        clip['hook_strength'] = hook_strength
        clip['story_clarity'] = story_clarity
        clip['payoff_strength'] = payoff_strength
        clip['quality_breakdown'] = {
            "duration_seconds": round(duration, 2),
            "event_type": event_type,
            "has_setup": has_setup,
            "has_conflict": has_conflict,
            "has_payoff": has_payoff,
            "watchability_score": watchability,
            "hook_strength": hook_strength,
            "story_clarity": story_clarity,
            "payoff_strength": payoff_strength,
        }
        clip['final_score'] = adjusted_score

    def save_scores(self, scored_clips: List[Dict], output_path: Path):
        """保存评分结果"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(scored_clips, f, ensure_ascii=False, indent=2)
        logger.info(f"评分结果已保存到: {output_path}")

def run_step3_scoring(timeline_path: Path, metadata_dir: Path = None, output_path: Optional[Path] = None, prompt_files: Dict = None, skill=None) -> List[Dict]:
    """
    运行Step 3: 内容评分与筛选

    Args:
        timeline_path: 时间线文件路径
        output_path: 输出文件路径
        prompt_files: 自定义提示词文件
        skill: 分类剪辑策略

    Returns:
        高分切片列表
    """
    # 加载时间线数据
    with open(timeline_path, 'r', encoding='utf-8') as f:
        timeline_data = json.load(f)

    # 创建评分器
    scorer = ClipScorer(prompt_files, skill=skill)

    # 评分
    scored_clips = scorer.score_clips(timeline_data)

    # 筛选高分切片（使用 skill 的阈值）
    threshold = skill.get_min_score_threshold() if skill else MIN_SCORE_THRESHOLD
    high_score_clips = [
        clip for clip in scored_clips
        if clip['final_score'] >= threshold and not clip.get('reject_reason')
    ]
    
    # 保存结果
    if metadata_dir is None:
        metadata_dir = METADATA_DIR
    
    # 保存所有评分后的片段（用于调试和分析）
    all_scored_path = metadata_dir / "step3_all_scored.json"
    scorer.save_scores(scored_clips, all_scored_path)
    
    # 保存筛选后的高分片段（用于后续步骤）
    if output_path is None:
        output_path = metadata_dir / "step3_high_score_clips.json"
        
    scorer.save_scores(high_score_clips, output_path)
    
    return high_score_clips
