"""The Brain — LLM-driven clip selection, editing decisions, and content strategy."""

import json
import logging
import random
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

from ..sources.manager import ClipResult, SourceManager
from ..copyright.guard import CopyrightGuard, CopyrightAnalysis
from ..niche.manager import NicheProfile
from ..clips.manager import ClipInfo
from ..subtitles.generator import SubtitleGenerator

logger = logging.getLogger("shortfactory.brain")


@dataclass
class ContentPlan:
    """A plan for generating a single short video."""
    clip: ClipResult
    niche: NicheProfile
    copyright_analysis: CopyrightAnalysis
    hook_text: str
    hashtags: list[str]
    title_suggestion: str
    description_suggestion: str
    edits: dict = field(default_factory=dict)
    # Edit details
    trim_start: float = 0.0
    trim_end: float = 0.0
    subtitle_style: str = "word_by_word"
    overlay_style: str = "viral"
    audio_source: str = "trending"
    transforms: list[str] = field(default_factory=list)
    
    def to_dict(self):
        from dataclasses import asdict
        d = asdict(self)
        d["clip"] = self.clip.to_dict()
        d["niche"] = self.niche.to_dict() if hasattr(self.niche, 'to_dict') else str(self.niche)
        d["copyright_analysis"] = self.copyright_analysis.to_dict()
        return d


class Brain:
    """The decision-making engine for ShortFactory.
    
    Decides:
    - What clips to search for based on niche
    - Which clips to use
    - How to edit them (copyright-safe)
    - What hooks/hashtags to use
    - How to schedule posts
    """
    
    def __init__(self, config: dict, source_manager: SourceManager,
                 copyright_guard: CopyrightGuard):
        self.config = config
        self.sources = source_manager
        self.copyright = copyright_guard
    
    def plan_content(self, niche: NicheProfile, count: int = 5) -> list[ContentPlan]:
        """Plan a batch of content for a niche."""
        plans = []
        
        # Get search queries for this niche
        queries = niche.search_queries.copy()
        if not queries:
            queries = [niche.name.replace("_", " ")]
        
        random.shuffle(queries)
        
        for i in range(count):
            query = queries[i % len(queries)]
            
            logger.info(f"🧠 Planning content {i+1}/{count}: searching for '{query}'")
            
            # Search for clips
            clips = self.sources.search(
                query=query,
                sources=niche.clip_sources,
                limit=3,
            )
            
            if not clips:
                logger.warning(f"No clips found for '{query}' — skipping")
                continue
            
            # Pick the best clip
            clip = self._select_best_clip(clips, niche)
            if not clip:
                continue
            
            # Analyze copyright
            analysis = self.copyright.analyze(
                clip_duration=clip.duration,
                source_license=clip.license,
                has_commentary=niche.require_commentary,
                clip_is_stock=(clip.content_type == "stock"),
            )
            
            # Check if risk is too high
            if analysis.risk_level == "critical":
                logger.warning(f"Clip '{clip.title}' has critical copyright risk — skipping")
                continue
            
            # Generate hook text
            hook = self._generate_hook(clip, niche)
            
            # Determine edits
            trim_end = min(clip.duration, analysis.max_duration_seconds)
            trim_start = max(0, clip.duration - analysis.max_duration_seconds) / 2 if clip.duration > analysis.max_duration_seconds else 0
            
            plan = ContentPlan(
                clip=clip,
                niche=niche,
                copyright_analysis=analysis,
                hook_text=hook,
                hashtags=self._generate_hashtags(clip, niche),
                title_suggestion=self._generate_title(clip, niche),
                description_suggestion=self._generate_description(clip, niche),
                trim_start=trim_start,
                trim_end=trim_end,
                subtitle_style=niche.subtitle_style,
                overlay_style=niche.overlay_style,
                audio_source=niche.audio_preference,
                transforms=self.copyright.get_transform_list(analysis),
                edits={
                    "speed_change": self._calculate_speed_change(analysis),
                    "color_shift": analysis.risk_level in ("high", "medium"),
                    "crop_mode": "smart" if clip.width > clip.height else "none",
                    "add_blur_bg": analysis.risk_level == "high",
                    "audio_volume": 0.1 if clip.license == "copyright" else 0.5,
                },
            )
            
            plans.append(plan)
            logger.info(f"  ✅ Planned: '{clip.title}' "
                       f"(risk: {analysis.risk_level}, score: {analysis.fair_use_score:.0f})")
        
        return plans
    
    def _select_best_clip(self, clips: list[ClipResult], 
                          niche: NicheProfile) -> Optional[ClipResult]:
        """Select the best clip from search results."""
        scored = []
        
        for clip in clips:
            score = 0
            
            # Prefer shorter clips (easier for fair use)
            if clip.duration <= 15:
                score += 20
            elif clip.duration <= 30:
                score += 10
            elif clip.duration <= 60:
                score += 5
            
            # Prefer free/CC content
            if clip.license == "cc0":
                score += 30
            elif clip.license == "cc_by":
                score += 25
            elif clip.license == "royalty_free":
                score += 20
            
            # Prefer clips with transcript (good for subtitles)
            if clip.transcript:
                score += 15
            
            # Prefer clips with download URLs
            if clip.download_url:
                score += 10
            
            # Mood matching
            if any(m in str(clip.tags) for m in niche.moods):
                score += 10
            
            scored.append((clip, score))
        
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[0][0] if scored else None
    
    def _generate_hook(self, clip: ClipResult, niche: NicheProfile) -> str:
        """Generate a hook text for a clip."""
        # Use niche templates first
        if niche.hook_templates:
            hook = random.choice(niche.hook_templates)
            
            # Customize based on clip content
            if clip.movie_title and "{" in hook:
                hook = hook.format(movie=clip.movie_title)
            
            return hook
        
        # Fallback: generate based on clip
        hooks = [
            f"Wait for it... 👀",
            f"This hits different 🔥",
            f"Nobody expected this 😱",
        ]
        return random.choice(hooks)
    
    def _generate_hashtags(self, clip: ClipResult, niche: NicheProfile) -> list[str]:
        """Generate hashtags for a post."""
        tags = niche.hashtags[:5].copy() if niche.hashtags else []
        
        # Add clip-specific tags
        if clip.movie_title:
            safe = clip.movie_title.replace(" ", "").replace(":", "")
            tags.append(f"#{safe}")
        
        if clip.content_type == "gameplay":
            tags.extend(["#gaming", "#clips"])
        
        # Always add these
        tags.extend(["#fyp", "#viral"])
        
        # Deduplicate and limit
        seen = set()
        unique = []
        for t in tags:
            if t.lower() not in seen:
                seen.add(t.lower())
                unique.append(t)
        
        return unique[:10]
    
    def _generate_title(self, clip: ClipResult, niche: NicheProfile) -> str:
        """Generate a title suggestion."""
        if clip.movie_title:
            return f"{clip.movie_title} - {clip.title[:50]}"
        return clip.title[:80]
    
    def _generate_description(self, clip: ClipResult, niche: NicheProfile) -> str:
        """Generate a description suggestion."""
        parts = []
        if clip.movie_title:
            parts.append(f"🎬 {clip.movie_title}")
        if clip.transcript:
            quote = clip.transcript[:150]
            parts.append(f'"{quote}"')
        parts.append(" ".join(self._generate_hashtags(clip, niche)[:5]))
        return "\n".join(parts)
    
    def _calculate_speed_change(self, analysis: CopyrightAnalysis) -> float:
        """Calculate video speed change for copyright protection."""
        if analysis.risk_level == "high":
            return 1.08  # 8% faster
        elif analysis.risk_level == "medium":
            return 1.05  # 5% faster
        return 1.0      # No change for low risk
