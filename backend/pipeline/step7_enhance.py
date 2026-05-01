"""
Step 7: clip enhancement - covers, burned subtitles, and publish copy.
"""
import json
import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from ..utils.text_processor import TextProcessor
from ..utils.video_processor import VideoProcessor

logger = logging.getLogger(__name__)

KEYWORD_TAGS = {
    "ACE": ["ACE", "ace", "五杀"],
    "残局": ["残局", "一打", "1v", "1V"],
    "翻盘": ["翻盘", "逆转", "反超"],
    "多杀": ["三杀", "四杀", "双杀", "多杀"],
    "暂停": ["暂停", "打停", "叫停"],
    "赛点": ["赛点", "局点", "图点"],
    "经济局": ["经济局", "混起", "ECO", "eco"],
}

REACTION_FIRST_KEYWORDS = {
    "ACE": 1.0,
    "ace": 1.0,
    "王牌": 1.0,
    "太完美": 0.95,
    "这都能": 0.92,
    "恐怖如斯": 0.88,
    "哇": 0.82,
    "炸": 0.82,
    "漂亮": 0.78,
    "极限": 0.76,
    "关键": 0.72,
    "没想到": 0.72,
    "回放": 0.7,
    "回顾": 0.7,
}

REACTION_HOOK_TEXTS = [
    "先看反应，再看发生了什么",
    "这波解说直接炸了",
    "前方高能，马上回放",
]


class ClipEnhancer:
    def __init__(
        self,
        input_video: Path,
        input_srt: Optional[Path],
        clips_dir: Path,
        output_dir: Path,
        metadata_dir: Path,
        skill=None,
    ):
        self.input_video = Path(input_video)
        self.input_srt = Path(input_srt) if input_srt else None
        self.clips_dir = Path(clips_dir)
        self.output_dir = Path(output_dir)
        self.metadata_dir = Path(metadata_dir)
        self.skill = skill
        self.covers_dir = self.output_dir / "covers"
        self.enhanced_dir = self.output_dir / "enhanced_clips"
        self.subtitle_dir = self.output_dir / "enhanced_subtitles"
        self.work_dir = self.output_dir / "reaction_first_work"
        self.covers_dir.mkdir(parents=True, exist_ok=True)
        self.enhanced_dir.mkdir(parents=True, exist_ok=True)
        self.subtitle_dir.mkdir(parents=True, exist_ok=True)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.text_processor = TextProcessor()
        self.srt_data = self.text_processor.parse_srt(self.input_srt) if self.input_srt and self.input_srt.exists() else []
        self.ffmpeg_path = self._resolve_executable("ffmpeg.exe")
        self.transition_seconds = 0.5

        # 音频过渡配置
        self.audio_priority_threshold = 0.75   # hook_strength >= 此值时走声音优先模式
        self.fade_out_duration = 0.8           # Hook 音频结尾淡出时长（声音优先）
        self.fade_in_duration_audio = 0.6      # Story 音频开头淡入时长（声音优先）
        self.fade_in_duration_visual = 1.5     # Story 音频开头淡入时长（画面优先）

    def _get_keyword_tags(self) -> Dict[str, List[str]]:
        """获取关键词标签映射，优先使用 skill 配置"""
        if self.skill:
            return self.skill.get_keyword_tags()
        return KEYWORD_TAGS

    def _get_reaction_first_keywords(self) -> Dict[str, float]:
        """获取反应前置检测关键词，优先使用 skill 配置"""
        if self.skill:
            return self.skill.get_reaction_first_keywords()
        return REACTION_FIRST_KEYWORDS

    def _get_reaction_hook_texts(self) -> List[str]:
        """获取前置钩子文案，优先使用 skill 配置"""
        if self.skill:
            return self.skill.get_reaction_hook_texts()
        return REACTION_HOOK_TEXTS

    def enhance(self, clips: List[Dict[str, Any]]) -> Dict[str, Any]:
        enhanced = []
        publish_items = []

        for clip in clips:
            clip_id = str(clip.get("id"))
            clip_file = self._find_clip_file(clip_id)
            if not clip_file:
                logger.warning("Clip file not found for clip %s", clip_id)
                enhanced.append(clip)
                continue

            title = str(clip.get("generated_title") or clip.get("title") or clip.get("outline") or f"clip_{clip_id}")
            reaction_info = self._build_reaction_first_info(clip)
            clip.update(reaction_info["metadata"])
            reaction_source_path = self._render_reaction_first_source(clip, reaction_info) or clip_file
            cover_path = self._generate_cover(clip, reaction_source_path, title)
            ass_path = self._generate_ass_subtitles(clip, title, reaction_info)
            enhanced_video_path = self._render_enhanced_clip(reaction_source_path, ass_path)
            publish_copy = self._build_publish_copy(clip, title)

            if cover_path:
                clip["cover_path"] = str(cover_path)
            if ass_path:
                clip["subtitle_ass_path"] = str(ass_path)
            if enhanced_video_path:
                clip["enhanced_video_path"] = str(enhanced_video_path)
            clip["publish_copy"] = publish_copy
            clip["enhancement_status"] = "completed" if enhanced_video_path or cover_path else "partial"

            enhanced.append(clip)
            publish_items.append({
                "id": clip_id,
                "title": title,
                "cover_path": clip.get("cover_path"),
                "video_path": str(clip_file),
                "enhanced_video_path": clip.get("enhanced_video_path"),
                **publish_copy,
            })

        clips_metadata_path = self.metadata_dir / "clips_metadata.json"
        with open(clips_metadata_path, "w", encoding="utf-8") as f:
            json.dump(enhanced, f, ensure_ascii=False, indent=2)

        publish_path = self.metadata_dir / "publish_copy.json"
        with open(publish_path, "w", encoding="utf-8") as f:
            json.dump(publish_items, f, ensure_ascii=False, indent=2)

        result = {
            "enhanced_count": len([c for c in enhanced if c.get("enhancement_status") in {"completed", "partial"}]),
            "cover_count": len([c for c in enhanced if c.get("cover_path")]),
            "subtitle_count": len([c for c in enhanced if c.get("subtitle_ass_path")]),
            "enhanced_video_count": len([c for c in enhanced if c.get("enhanced_video_path")]),
            "publish_copy_path": str(publish_path),
        }
        with open(self.output_dir / "step7_enhance_output.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        return result

    def _seconds_to_srt_time(self, seconds: float) -> str:
        return VideoProcessor.convert_seconds_to_ffmpeg_time(max(0.0, seconds)).replace(".", ",")

    def _subtitle_seconds(self, sub: Dict[str, Any]) -> Tuple[float, float]:
        return self._time_to_seconds(sub["start_time"]), self._time_to_seconds(sub["end_time"])

    def _reaction_score(self, text: str) -> float:
        score = 0.0
        for keyword, weight in self._get_reaction_first_keywords().items():
            if keyword in text:
                score = max(score, weight)
        if text.count("!") + text.count("！") >= 2:
            score = min(1.0, score + 0.08)
        return round(score, 2)

    def _find_best_reaction_subtitle(self, story_start: float, story_end: float) -> Optional[Dict[str, Any]]:
        best = None
        for sub in self.srt_data:
            sub_start, sub_end = self._subtitle_seconds(sub)
            if sub_end < story_start or sub_start > story_end:
                continue
            score = self._reaction_score(str(sub.get("text", "")))
            if score <= 0:
                continue
            candidate = {
                "start": sub_start,
                "end": sub_end,
                "text": str(sub.get("text", "")).replace("\n", " "),
                "score": score,
            }
            if not best or candidate["score"] > best["score"] or (
                candidate["score"] == best["score"] and candidate["start"] > best["start"]
            ):
                best = candidate
        return best

    def _build_reaction_first_info(self, clip: Dict[str, Any]) -> Dict[str, Any]:
        clip_start = self._time_to_seconds(clip.get("start_time"))
        clip_end = self._time_to_seconds(clip.get("end_time"))
        original_start = self._time_to_seconds(clip.get("original_start_time", clip.get("start_time")))
        original_end = self._time_to_seconds(clip.get("original_end_time", clip.get("end_time")))
        if original_end <= original_start:
            original_start, original_end = clip_start, clip_end

        search_start = max(clip_start, original_start)
        search_end = min(clip_end, original_end)
        reaction = self._find_best_reaction_subtitle(search_start, search_end)

        if reaction:
            hook_start = max(clip_start, reaction["start"] - 1.2)
            hook_end = min(clip_end, max(reaction["end"] + 1.2, hook_start + 2.0))
            hook_end = min(hook_end, hook_start + 4.0)
            hook_text = reaction["text"]
            hook_strength = reaction["score"]
            peak_time = reaction["start"]
        else:
            peak_time = max(search_start, min(search_end, search_end - 3.0))
            hook_start = max(clip_start, peak_time - 2.0)
            hook_end = min(clip_end, hook_start + 3.0)
            hook_text = str(clip.get("hook_text") or self._get_reaction_hook_texts()[0])
            hook_strength = float(clip.get("hook_strength") or 0.45)

        context_before = 18.0 if hook_strength >= 0.85 else 12.0
        context_after = 6.0
        story_start = max(clip_start, min(original_start, hook_start - context_before))
        story_end = min(clip_end, max(original_end, hook_end + context_after))
        max_story_duration = 75.0
        if story_end - story_start > max_story_duration:
            story_start = max(clip_start, hook_start - context_before)
            story_end = min(clip_end, hook_end + context_after)

        if story_end <= story_start:
            story_start, story_end = clip_start, clip_end

        hook_duration = max(0.2, hook_end - hook_start)
        story_duration = max(0.2, story_end - story_start)
        metadata = {
            "template_type": "reaction_first",
            "hook_start_time": self._seconds_to_srt_time(hook_start),
            "hook_end_time": self._seconds_to_srt_time(hook_end),
            "story_start_time": self._seconds_to_srt_time(story_start),
            "story_end_time": self._seconds_to_srt_time(story_end),
            "peak_time": self._seconds_to_srt_time(peak_time),
            "hook_text": hook_text,
            "hook_strength": round(hook_strength, 2),
            "story_clarity": max(float(clip.get("story_clarity") or 0), 0.75 if story_duration >= 20 else 0.6),
            "payoff_strength": max(float(clip.get("payoff_strength") or 0), 0.72 if hook_strength >= 0.7 else 0.55),
        }
        retention_score = round(
            metadata["hook_strength"] * 0.45
            + metadata["story_clarity"] * 0.25
            + metadata["payoff_strength"] * 0.30,
            2,
        )
        current_score = float(clip.get("final_score") or 0)
        if metadata["hook_strength"] < 0.55:
            metadata["final_score"] = min(current_score, 0.68)
        else:
            metadata["final_score"] = round((current_score * 0.72) + (retention_score * 0.28), 2)
        quality = dict(clip.get("quality_breakdown") or {})
        quality.update({
            "hook_strength": metadata["hook_strength"],
            "story_clarity": metadata["story_clarity"],
            "payoff_strength": metadata["payoff_strength"],
            "retention_score": retention_score,
        })
        metadata["quality_breakdown"] = quality

        return {
            "hook_start": hook_start,
            "hook_end": hook_end,
            "story_start": story_start,
            "story_end": story_end,
            "hook_duration": hook_duration,
            "story_duration": story_duration,
            "metadata": metadata,
        }

    def _find_clip_file(self, clip_id: str) -> Optional[Path]:
        matches = sorted(self.clips_dir.glob(f"{clip_id}_*.mp4"))
        return matches[0] if matches else None

    def _clip_duration(self, clip: Dict[str, Any]) -> float:
        try:
            start = self._time_to_seconds(clip.get("start_time"))
            end = self._time_to_seconds(clip.get("end_time"))
            return max(0.0, end - start)
        except Exception:
            return 0.0

    def _time_to_seconds(self, value: Any) -> float:
        if isinstance(value, (int, float)):
            return float(value)
        return VideoProcessor.convert_ffmpeg_time_to_seconds(str(value).replace(",", "."))

    def _ass_time(self, seconds: float) -> str:
        seconds = max(0.0, seconds)
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        centiseconds = int((seconds - int(seconds)) * 100)
        return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"

    def _font_path(self) -> str:
        candidates = [
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        ]
        for candidate in candidates:
            if Path(candidate).exists():
                return candidate
        return ""

    def _resolve_executable(self, executable: str) -> str:
        resolved = shutil.which(executable) or shutil.which(executable.replace(".exe", ""))
        if resolved:
            return resolved

        fixed_candidates = [
            Path(__file__).resolve().parents[2] / "tools" / "ffmpeg" / executable,
            Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages" / "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe" / "ffmpeg-8.1-full_build" / "bin" / executable,
        ]
        for candidate in fixed_candidates:
            try:
                if candidate.exists():
                    return str(candidate)
            except PermissionError:
                continue

        search_roots = [
            Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages",
            Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Links",
            Path.home() / "AppData" / "Local" / "Microsoft" / "WindowsApps",
        ]
        for root in search_roots:
            try:
                if not root.exists():
                    continue
                matches = list(root.rglob(executable))
                if matches:
                    return str(matches[0])
            except PermissionError:
                continue
        return executable

    def _extract_frame(self, video_path: Path, output_path: Path, offset_seconds: float) -> bool:
        cmd = [
            self.ffmpeg_path,
            "-ss", f"{max(0.0, offset_seconds):.2f}",
            "-i", str(video_path),
            "-vframes", "1",
            "-q:v", "2",
            "-y",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        return result.returncode == 0 and output_path.exists()

    def _extract_segment(self, start: float, end: float, output_path: Path) -> bool:
        duration = max(0.2, end - start)
        if output_path.exists() and output_path.stat().st_size > 0:
            return True
        cmd = [
            self.ffmpeg_path,
            "-ss", f"{max(0.0, start):.3f}",
            "-i", str(self.input_video),
            "-t", f"{duration:.3f}",
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "22",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "48000",
            "-ac", "2",
            "-y",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if result.returncode == 0 and output_path.exists():
            return True
        logger.warning("Reaction segment extract failed: %s", result.stderr[-500:])
        return False

    def _create_transition_clip(self, output_path: Path) -> bool:
        if output_path.exists() and output_path.stat().st_size > 0:
            return True
        cmd = [
            self.ffmpeg_path,
            "-f", "lavfi",
            "-i", f"color=c=black:s=1920x1080:r=30:d={self.transition_seconds}",
            "-f", "lavfi",
            "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-t", f"{self.transition_seconds}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "24",
            "-c:a", "aac",
            "-shortest",
            "-y",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        return result.returncode == 0 and output_path.exists()

    def _determine_transition_mode(self, hook_strength: float) -> str:
        """根据 hook_strength 选择过渡模式。

        - "audio_priority": 反应音频有价值，平滑淡出+淡入
        - "visual_priority": 画面更重要，Story 音频柔和渐入
        """
        if hook_strength >= self.audio_priority_threshold:
            return "audio_priority"
        return "visual_priority"

    def _build_audio_priority_filters(
        self, hook_dur: float, trans_dur: float, story_dur: float,
    ) -> str:
        """声音优先模式：Hook 淡出 + Story 淡入。"""
        fade_out_start = max(0.0, hook_dur - self.fade_out_duration)
        scale_filter = (
            "scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"
        )
        parts = [
            # Hook: 视频裁剪 + 缩放
            f"[0:v]trim=start=0:end={hook_dur:.3f},setpts=PTS-STARTPTS,{scale_filter}[hook_v]",
            # Hook: 音频裁剪 + 结尾淡出
            f"[0:a]atrim=start=0:end={hook_dur:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=out:st={fade_out_start:.3f}:d={self.fade_out_duration:.3f}[hook_a]",
            # Story: 视频裁剪 + 缩放
            f"[1:v]trim=start=0:end={story_dur:.3f},setpts=PTS-STARTPTS,{scale_filter}[story_v]",
            # Story: 音频裁剪 + 开头淡入
            f"[1:a]atrim=start=0:end={story_dur:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={self.fade_in_duration_audio:.3f}[story_a]",
            # 过渡：黑屏 + 静音
            f"color=c=black:s=1920x1080:r=30:d={trans_dur:.3f},format=yuv420p[trans_v]",
            f"anullsrc=channel_layout=stereo:sample_rate=48000,"
            f"atrim=0:{trans_dur:.3f}[trans_a]",
            # 拼接三段
            "[hook_v][hook_a][trans_v][trans_a][story_v][story_a]"
            "concat=n=3:v=1:a=1[outv][outa]",
        ]
        return ";".join(parts)

    def _build_visual_priority_filters(
        self, hook_dur: float, trans_dur: float, story_dur: float,
    ) -> str:
        """画面优先模式：Hook 硬切 + Story 音频柔和渐入。"""
        scale_filter = (
            "scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"
        )
        parts = [
            # Hook: 视频裁剪 + 缩放
            f"[0:v]trim=start=0:end={hook_dur:.3f},setpts=PTS-STARTPTS,{scale_filter}[hook_v]",
            # Hook: 音频裁剪（不做淡出，硬切）
            f"[0:a]atrim=start=0:end={hook_dur:.3f},asetpts=PTS-STARTPTS[hook_a]",
            # Story: 视频裁剪 + 缩放
            f"[1:v]trim=start=0:end={story_dur:.3f},setpts=PTS-STARTPTS,{scale_filter}[story_v]",
            # Story: 音频裁剪 + 开头柔和渐入（更长时间）
            f"[1:a]atrim=start=0:end={story_dur:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={self.fade_in_duration_visual:.3f}[story_a]",
            # 过渡：黑屏 + 静音
            f"color=c=black:s=1920x1080:r=30:d={trans_dur:.3f},format=yuv420p[trans_v]",
            f"anullsrc=channel_layout=stereo:sample_rate=48000,"
            f"atrim=0:{trans_dur:.3f}[trans_a]",
            # 拼接三段
            "[hook_v][hook_a][trans_v][trans_a][story_v][story_a]"
            "concat=n=3:v=1:a=1[outv][outa]",
        ]
        return ";".join(parts)

    def _render_reaction_first_single_pass(
        self, clip: Dict[str, Any], reaction_info: Dict[str, Any],
    ) -> Optional[Path]:
        """单次 FFmpeg filter_complex 渲染 reaction_first 视频（带音频过渡）。"""
        try:
            clip_id = str(clip.get("id"))
            work = self.work_dir / clip_id
            work.mkdir(parents=True, exist_ok=True)
            output_path = work / f"{clip_id}_reaction_first_source.mp4"

            if output_path.exists() and output_path.stat().st_size > 0:
                return output_path

            hook_start = reaction_info["hook_start"]
            hook_end = reaction_info["hook_end"]
            story_start = reaction_info["story_start"]
            story_end = reaction_info["story_end"]
            hook_dur = reaction_info["hook_duration"]
            story_dur = reaction_info["story_duration"]
            trans_dur = self.transition_seconds

            hook_strength = reaction_info["metadata"].get("hook_strength", 0.45)
            mode = self._determine_transition_mode(hook_strength)

            logger.info(
                "Rendering reaction-first clip %s mode=%s hook_strength=%.2f hook=%.1f-%.1f story=%.1f-%.1f",
                clip_id, mode, hook_strength, hook_start, hook_end, story_start, story_end,
            )

            if mode == "audio_priority":
                filter_graph = self._build_audio_priority_filters(hook_dur, trans_dur, story_dur)
            else:
                filter_graph = self._build_visual_priority_filters(hook_dur, trans_dur, story_dur)

            cmd = [
                self.ffmpeg_path,
                # Input 0: 快速 seek 到 hook 起始位置
                "-ss", f"{max(0.0, hook_start):.3f}",
                "-i", str(self.input_video),
                # Input 1: 快速 seek 到 story 起始位置
                "-ss", f"{max(0.0, story_start):.3f}",
                "-i", str(self.input_video),
                # filter_complex
                "-filter_complex", filter_graph,
                "-map", "[outv]",
                "-map", "[outa]",
                # 视频编码
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "22",
                # 音频编码
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "48000",
                "-ac", "2",
                "-y",
                str(output_path),
            ]

            result = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore",
            )
            if result.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                logger.info("Reaction-first single-pass rendered: %s (%.1f KB)", clip_id, output_path.stat().st_size / 1024)
                return output_path

            logger.warning(
                "Reaction-first single-pass failed for %s mode=%s: %s",
                clip_id, mode, result.stderr[-500:] if result.stderr else "unknown",
            )
            return None
        except Exception as exc:
            logger.warning("Reaction-first single-pass exception for %s: %s", clip.get("id"), exc)
            return None

    def _concat_file_path(self, path: Path) -> str:
        escaped = str(path.resolve()).replace("\\", "/").replace("'", "'\\''")
        return f"file '{escaped}'"

    def _render_reaction_first_source(self, clip: Dict[str, Any], reaction_info: Dict[str, Any]) -> Optional[Path]:
        # 优先使用单次渲染（带音频平滑过渡）
        result = self._render_reaction_first_single_pass(clip, reaction_info)
        if result:
            return result

        # 回退到旧的 concat 方式
        logger.info("Falling back to concat-based rendering for clip %s", clip.get("id"))
        try:
            clip_id = str(clip.get("id"))
            work = self.work_dir / clip_id
            work.mkdir(parents=True, exist_ok=True)
            hook_path = work / "hook.mp4"
            transition_path = work / "transition.mp4"
            story_path = work / "story.mp4"
            output_path = work / f"{clip_id}_reaction_first_source.mp4"

            if output_path.exists() and output_path.stat().st_size > 0:
                return output_path

            ok = (
                self._extract_segment(reaction_info["hook_start"], reaction_info["hook_end"], hook_path)
                and self._create_transition_clip(transition_path)
                and self._extract_segment(reaction_info["story_start"], reaction_info["story_end"], story_path)
            )
            if not ok:
                return None

            concat_path = work / "concat.txt"
            concat_path.write_text(
                "\n".join([
                    self._concat_file_path(hook_path),
                    self._concat_file_path(transition_path),
                    self._concat_file_path(story_path),
                ]),
                encoding="utf-8",
            )
            cmd = [
                self.ffmpeg_path,
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_path),
                "-c", "copy",
                "-y",
                str(output_path),
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
            if result.returncode == 0 and output_path.exists():
                return output_path
            logger.warning("Reaction-first concat failed for %s: %s", clip_id, result.stderr[-500:])
            return None
        except Exception as exc:
            logger.warning("Reaction-first render failed for %s: %s", clip.get("id"), exc)
            return None

    def _wrap_title(self, title: str, max_chars: int = 14) -> List[str]:
        clean = re.sub(r"\s+", "", title.strip())
        if not clean:
            return ["精彩高光"]
        return [clean[i:i + max_chars] for i in range(0, min(len(clean), max_chars * 2), max_chars)]

    def _generate_cover(self, clip: Dict[str, Any], clip_file: Path, title: str) -> Optional[Path]:
        try:
            clip_id = str(clip.get("id"))
            frame_path = self.covers_dir / f"{clip_id}_frame.jpg"
            suffix = "_reaction_first" if clip.get("template_type") == "reaction_first" else ""
            cover_path = self.covers_dir / f"{clip_id}{suffix}_cover.jpg"
            if cover_path.exists():
                return cover_path
            offset = min(max(self._clip_duration(clip) * 0.45, 2.0), 12.0)
            if not self._extract_frame(clip_file, frame_path, offset):
                return None

            image = Image.open(frame_path).convert("RGB")
            draw = ImageDraw.Draw(image, "RGBA")
            width, height = image.size
            draw.rectangle([(0, int(height * 0.48)), (width, height)], fill=(0, 0, 0, 150))

            font_path = self._font_path()
            title_font = ImageFont.truetype(font_path, max(42, width // 18)) if font_path else ImageFont.load_default()
            small_font = ImageFont.truetype(font_path, max(24, width // 38)) if font_path else ImageFont.load_default()

            y = int(height * 0.56)
            for line in self._wrap_title(title):
                bbox = draw.textbbox((0, 0), line, font=title_font)
                x = max(30, (width - (bbox[2] - bbox[0])) // 2)
                for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3)]:
                    draw.text((x + dx, y + dy), line, font=title_font, fill=(0, 0, 0, 230))
                draw.text((x, y), line, font=title_font, fill=(255, 236, 66, 255))
                y += bbox[3] - bbox[1] + 10

            event_type = str(clip.get("event_type") or "高光")
            badge = f"反应前置 / {event_type}"
            draw.rounded_rectangle([(32, 32), (32 + len(badge) * 24, 82)], radius=8, fill=(255, 42, 76, 230))
            draw.text((48, 43), badge, font=small_font, fill=(255, 255, 255, 255))
            image.save(cover_path, quality=92)
            frame_path.unlink(missing_ok=True)
            return cover_path
        except Exception as exc:
            logger.warning("Generate cover failed for %s: %s", clip.get("id"), exc)
            return None

    def _subtitle_entries_for_source_range(
        self,
        source_start: float,
        source_end: float,
        output_offset: float = 0.0,
    ) -> List[Dict[str, Any]]:
        if not self.srt_data:
            return []
        entries = []
        for sub in self.srt_data:
            sub_start = self._time_to_seconds(sub["start_time"])
            sub_end = self._time_to_seconds(sub["end_time"])
            if sub_end < source_start or sub_start > source_end:
                continue
            entries.append({
                "start": max(0.0, sub_start - source_start) + output_offset,
                "end": max(0.2, sub_end - source_start) + output_offset,
                "text": sub["text"].replace("\n", " "),
            })
        # 字幕违禁语哔声替换
        from ...utils.profanity_filter import beep_text
        for entry in entries:
            entry["text"] = beep_text(entry["text"])
        return entries

    def _subtitle_entries_for_clip(
        self,
        clip: Dict[str, Any],
        reaction_info: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        if reaction_info:
            hook_duration = reaction_info["hook_duration"]
            story_offset = hook_duration + self.transition_seconds
            # 过滤 hook_text 中的违禁语
            from ...utils.profanity_filter import filter_text
            hook_text = filter_text(str(clip.get("hook_text") or self._get_reaction_hook_texts()[0]))
            entries = [
                {
                    "start": 0.0,
                    "end": min(2.4, hook_duration),
                    "text": hook_text,
                    "style": "Hook",
                },
                {
                    "start": max(0.0, hook_duration),
                    "end": hook_duration + self.transition_seconds,
                    "text": "回放发生了什么",
                    "style": "Title",
                },
            ]
            entries.extend(self._subtitle_entries_for_source_range(
                reaction_info["hook_start"],
                reaction_info["hook_end"],
                0.0,
            ))
            story_entries = self._subtitle_entries_for_source_range(
                reaction_info["story_start"],
                reaction_info["story_end"],
                story_offset,
            )
            for entry in story_entries:
                if self._contains_keyword(entry["text"]):
                    entry["style"] = "Highlight"
            entries.extend(story_entries)
            return entries

        clip_start = self._time_to_seconds(clip.get("start_time"))
        clip_end = self._time_to_seconds(clip.get("end_time"))
        return self._subtitle_entries_for_source_range(clip_start, clip_end)

    def _contains_keyword(self, text: str) -> bool:
        return any(any(keyword in text for keyword in keywords) for keywords in self._get_keyword_tags().values())

    def _generate_ass_subtitles(
        self,
        clip: Dict[str, Any],
        title: str,
        reaction_info: Optional[Dict[str, Any]] = None,
    ) -> Optional[Path]:
        try:
            entries = self._subtitle_entries_for_clip(clip, reaction_info)
            if not entries:
                return None

            clip_id = str(clip.get("id"))
            suffix = "_reaction_first" if reaction_info else ""
            ass_path = self.subtitle_dir / f"{clip_id}{suffix}.ass"
            font_name = "Microsoft YaHei"
            lines = [
                "[Script Info]",
                "ScriptType: v4.00+",
                "PlayResX: 1920",
                "PlayResY: 1080",
                "",
                "[V4+ Styles]",
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
                f"Style: Default,{font_name},56,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,80,80,72,1",
                f"Style: Highlight,{font_name},64,&H003EECFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,5,1,2,80,80,72,1",
                f"Style: Hook,{font_name},72,&H003EECFF,&H000000FF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,6,1,5,80,80,80,1",
                f"Style: Title,{font_name},72,&H00FFFFFF,&H000000FF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,5,1,5,80,80,80,1",
                "",
                "[Events]",
                "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            ]
            for entry in entries:
                style = entry.get("style") or ("Highlight" if self._contains_keyword(entry["text"]) else "Default")
                text = entry["text"].replace("{", "").replace("}", "")
                lines.append(f"Dialogue: 0,{self._ass_time(entry['start'])},{self._ass_time(entry['end'])},{style},,0,0,0,,{text}")
            ass_path.write_text("\n".join(lines), encoding="utf-8")
            return ass_path
        except Exception as exc:
            logger.warning("Generate subtitles failed for %s: %s", clip.get("id"), exc)
            return None

    def _ffmpeg_filter_path(self, path: Path) -> str:
        return str(path.resolve()).replace("\\", "/").replace(":", "\\:")

    def _render_enhanced_clip(self, clip_file: Path, ass_path: Optional[Path]) -> Optional[Path]:
        if not ass_path:
            return None
        output_path = self.enhanced_dir / clip_file.name
        if output_path.exists() and output_path.stat().st_size > 0:
            return output_path
        subtitle_filter = f"ass='{self._ffmpeg_filter_path(ass_path)}'"
        cmd = [
            self.ffmpeg_path,
            "-i", str(clip_file),
            "-vf", subtitle_filter,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-c:a", "copy",
            "-y",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if result.returncode == 0 and output_path.exists():
            return output_path
        logger.warning("Enhanced render failed for %s: %s", clip_file.name, result.stderr[-500:])
        try:
            shutil.copy2(clip_file, output_path)
            return output_path
        except Exception:
            return None

    def _build_publish_copy(self, clip: Dict[str, Any], title: str) -> Dict[str, Any]:
        text = " ".join([
            title,
            str(clip.get("outline", "")),
            str(clip.get("content", "")),
            str(clip.get("recommend_reason", "")),
        ])
        # 使用 skill 提供的发布标签，或使用默认逻辑
        if self.skill:
            tags = self.skill.get_publish_tags(title)
            for tag, keywords in self._get_keyword_tags().items():
                if any(keyword in text for keyword in keywords):
                    tags.append(tag)
        else:
            tags = ["VCTCN", "无畏契约", "电竞高光"]
            for tag, keywords in KEYWORD_TAGS.items():
                if any(keyword in text for keyword in keywords):
                    tags.append(tag)
        tags = list(dict.fromkeys(tags))[:10]
        hook_text = clip.get("hook_text")
        description = clip.get("recommend_reason") or f"{title}，先看解说反应，再回放关键操作。"
        if hook_text:
            description = f"{hook_text}。{description}"
        # 使用 skill 提供的描述后缀
        if self.skill:
            suffix = self.skill.get_publish_description_suffix(title)
            if suffix:
                description = f"{description} {suffix}"
        return {
            "description": description,
            "tags": tags,
            "platform_titles": {
                "bilibili": title,
                "douyin": f"{title} #{' #'.join(tags[:3])}",
            },
        }


def run_step7_enhance(
    clips_metadata_path: Path,
    input_video: Path,
    input_srt: Optional[Path],
    clips_dir: Path,
    output_dir: Path,
    metadata_dir: Path,
    skill=None,
) -> Dict[str, Any]:
    with open(clips_metadata_path, "r", encoding="utf-8") as f:
        clips = json.load(f)

    enhancer = ClipEnhancer(
        input_video=Path(input_video),
        input_srt=Path(input_srt) if input_srt else None,
        clips_dir=Path(clips_dir),
        output_dir=Path(output_dir),
        metadata_dir=Path(metadata_dir),
        skill=skill,
    )
    return enhancer.enhance(clips)
