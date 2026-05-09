"""Batch orchestrator — ties together trends, clips, subtitles, and assembly."""

import json
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field, asdict

from .trends.fetcher import TrendManager, TrendingAudio
from .clips.manager import ClipManager, ClipInfo
from .subtitles.generator import SubtitleGenerator
from .assembly.engine import VideoAssembler, QuickAssembler, AssemblyRequest
from .overlays.composer import OverlayComposer
from .utils.common import load_config, setup_logging, ensure_dir, timestamp_name

logger = logging.getLogger("shortfactory.orchestrator")


@dataclass
class MatchPair:
    """A matched pair of clip + trending audio."""
    clip: ClipInfo
    trend: TrendingAudio
    score: float = 0.0
    reason: str = ""


@dataclass
class JobResult:
    """Result of a single video generation job."""
    clip_path: str
    trend_name: str
    output_path: Optional[str] = None
    subtitle_path: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    duration: float = 0.0
    
    def to_dict(self):
        return asdict(self)


class Orchestrator:
    """Main orchestrator — manages the full pipeline."""
    
    def __init__(self, config: dict):
        self.config = config
        self.trend_manager = TrendManager(config)
        self.clip_manager = ClipManager(config)
        self.subtitle_generator = SubtitleGenerator(config)
        self.quick_assembler = QuickAssembler(config)
        self.output_dir = Path(config.get("batch", {}).get("output_dir", "./output"))
        ensure_dir(self.output_dir)
    
    def run_full_pipeline(self, 
                          clip_dir: Optional[str] = None,
                          max_shorts: int = 10,
                          fetch_trends: bool = True,
                          generate_subtitles: bool = True,
                          hook_text_template: str = "Watch this 👀",
                          watermark: Optional[str] = None) -> list[JobResult]:
        """Run the complete pipeline: trends → clips → subtitles → assembly."""
        
        results = []
        
        # Step 1: Fetch trending audio
        if fetch_trends:
            logger.info("📡 Step 1: Fetching trending audio...")
            trends = self.trend_manager.fetch_all_trends()
            logger.info(f"   Found {len(trends)} trending audio tracks")
        else:
            trends = self.trend_manager.get_cached_trends()
            logger.info(f"📡 Using {len(trends)} cached trends")
        
        if not trends:
            logger.warning("No trends available. Cannot generate shorts.")
            return results
        
        # Step 2: Index clips
        logger.info("🎬 Step 2: Indexing clips...")
        if clip_dir:
            clips = self.clip_manager.index_directory(clip_dir)
        else:
            clips = self.clip_manager.list_clips()
            clips = self.clip_manager.get_clips_for_short()
        
        logger.info(f"   Found {len(clips)} clips")
        
        if not clips:
            logger.warning("No clips available. Add clips to your clip directory.")
            return results
        
        # Step 3: Match clips to trends
        logger.info("🔗 Step 3: Matching clips to trends...")
        matches = self._match_clips_to_trends(clips, trends, max_shorts)
        logger.info(f"   Generated {len(matches)} clip-trend matches")
        
        # Step 4: Process each match
        for i, match in enumerate(matches[:max_shorts]):
            logger.info(f"🎥 Processing {i+1}/{min(len(matches), max_shorts)}: "
                       f"{match.clip.filename} + {match.trend.name}")
            
            result = self._process_match(
                match, 
                generate_subtitles=generate_subtitles,
                hook_text=hook_text_template,
                watermark=watermark
            )
            results.append(result)
        
        # Summary
        successful = sum(1 for r in results if r.success)
        logger.info(f"\n{'='*50}")
        logger.info(f"Pipeline complete: {successful}/{len(results)} shorts generated")
        logger.info(f"Output directory: {self.output_dir}")
        
        return results
    
    def _match_clips_to_trends(self, clips: list[ClipInfo], 
                                trends: list[TrendingAudio],
                                max_matches: int) -> list[MatchPair]:
        """Match clips to trending audio based on mood/genre/tags."""
        matches = []
        
        for trend in trends:
            # Find clips that match this trend's vibe
            matched_clips = self.clip_manager.match_trend_to_clips(
                trend_tags=trend.tags,
                trend_name=trend.name
            )
            
            for clip in matched_clips:
                # Calculate match score
                score = self._calculate_match_score(clip, trend)
                reason = self._explain_match(clip, trend)
                
                matches.append(MatchPair(
                    clip=clip,
                    trend=trend,
                    score=score,
                    reason=reason
                ))
        
        # Sort by score and return top matches
        matches.sort(key=lambda m: m.score, reverse=True)
        
        # Deduplicate: don't use the same clip twice
        used_clips = set()
        unique_matches = []
        for match in matches:
            if match.clip.path not in used_clips:
                unique_matches.append(match)
                used_clips.add(match.clip.path)
        
        return unique_matches[:max_matches]
    
    def _calculate_match_score(self, clip: ClipInfo, trend: TrendingAudio) -> float:
        """Calculate how well a clip matches a trend."""
        score = 0.0
        
        # Tag overlap
        clip_tags = set(clip.mood + clip.genre + clip.scene_type)
        trend_tags = set(t.lower() for t in trend.tags)
        overlap = clip_tags & trend_tags
        score += len(overlap) * 15
        
        # Trend score bonus
        score += trend.trend_score * 0.3
        
        # Duration bonus (sweet spot: 15-45s)
        if 15 <= clip.duration <= 45:
            score += 20
        elif 10 <= clip.duration <= 60:
            score += 10
        
        # Dialogue bonus (good for subtitles)
        if "dialogue" in clip.scene_type:
            score += 10
        
        return score
    
    def _explain_match(self, clip: ClipInfo, trend: TrendingAudio) -> str:
        """Explain why this clip matches this trend."""
        reasons = []
        clip_tags = set(clip.mood + clip.genre + clip.scene_type)
        trend_tags = set(t.lower() for t in trend.tags)
        overlap = clip_tags & trend_tags
        
        if overlap:
            reasons.append(f"Matching tags: {', '.join(overlap)}")
        if "dialogue" in clip.scene_type:
            reasons.append("Has dialogue for subtitles")
        if 15 <= clip.duration <= 45:
            reasons.append(f"Ideal duration ({clip.duration:.0f}s)")
        
        return "; ".join(reasons) if reasons else "General match"
    
    def _process_match(self, match: MatchPair,
                       generate_subtitles: bool = True,
                       hook_text: Optional[str] = None,
                       watermark: Optional[str] = None) -> JobResult:
        """Process a single clip-trend match."""
        result = JobResult(
            clip_path=match.clip.path,
            trend_name=match.trend.name
        )
        
        try:
            subtitle_path = None
            
            # Generate subtitles
            if generate_subtitles:
                logger.info(f"   Generating subtitles...")
                sub_result = self.subtitle_generator.generate_from_file(
                    match.clip.path,
                    str(self.output_dir / "subtitles"),
                    formats=["ass"]
                )
                subtitle_path = sub_result.get("files", {}).get("ass")
                result.subtitle_path = subtitle_path
            
            # Download trending audio if available
            audio_path = match.trend.local_path
            if not audio_path and match.trend.audio_url:
                audio_path = self.trend_manager.download_audio(match.trend)
            
            # Generate hook text based on clip content
            hook = hook_text
            if not hook:
                hook = self._generate_hook_text(match)
            
            # Assemble the short
            logger.info(f"   Assembling video...")
            output = self.quick_assembler.make_short(
                clip_path=match.clip.path,
                output_dir=str(self.output_dir),
                trending_audio=audio_path,
                subtitle_path=subtitle_path,
                hook_text=hook,
                watermark=watermark,
                max_duration=self.config.get("video", {}).get("max_duration", 60)
            )
            
            result.output_path = output
            result.success = True
            result.duration = match.clip.duration
            
        except Exception as e:
            logger.error(f"   ❌ Failed: {e}")
            result.error = str(e)
        
        return result
    
    def _generate_hook_text(self, match: MatchPair) -> str:
        """Generate an engaging hook text for a clip-trend pair."""
        clip = match.clip
        
        hooks = [
            f"This scene hits different 🔥",
            f"Wait for it... 😱",
            f"POV: When {match.trend.name} plays",
            f"No way they did this 💀",
            f"This is why {clip.source or 'this movie'} is legendary",
            f"Tell me you haven't seen this without telling me",
            f"The way this scene hits 😤",
        ]
        
        # Use clip mood to customize
        if "dramatic" in clip.mood:
            hooks.insert(0, "The tension is unreal 😰")
        if "funny" in clip.mood:
            hooks.insert(0, "I can't stop laughing 😂")
        if "action" in clip.mood:
            hooks.insert(0, "This action scene is insane 🔥")
        if "scary" in clip.mood:
            hooks.insert(0, "I jumped out of my seat 😱")
        
        return hooks[0]
    
    def save_results(self, results: list[JobResult], filename: str = "pipeline_results.json"):
        """Save pipeline results to JSON."""
        results_path = self.output_dir / filename
        with open(results_path, "w") as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "total": len(results),
                "successful": sum(1 for r in results if r.success),
                "results": [r.to_dict() for r in results]
            }, f, indent=2)
        logger.info(f"Results saved to {results_path}")


# CLI entry point helpers
def list_available_sources(clip_dir: str = "./clips") -> dict:
    """List what's available in the clip directory."""
    clip_dir = Path(clip_dir)
    if not clip_dir.exists():
        return {"error": f"Directory not found: {clip_dir}"}
    
    videos = []
    for ext in [".mp4", ".mkv", ".avi", ".mov", ".webm"]:
        videos.extend(clip_dir.rglob(f"*{ext}"))
    
    return {
        "directory": str(clip_dir),
        "total_videos": len(videos),
        "videos": [str(v.relative_to(clip_dir)) for v in videos]
    }
