"""V2 Orchestrator — autonomous clip-hunting + copyright-safe short generation."""

import json
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field, asdict

from .sources.manager import SourceManager, ClipResult
from .copyright.guard import CopyrightGuard, CopyrightAnalysis
from .niche.manager import NicheManager, NicheProfile
from .brain.planner import Brain, ContentPlan
from .clips.manager import ClipManager
from .subtitles.generator import SubtitleGenerator
from .assembly.engine import QuickAssembler
from .overlays.composer import OverlayComposer
from .utils.common import load_config, setup_logging, ensure_dir, timestamp_name

# Try to import HyperFrames bridge
try:
    from .hyperframes.bridge import HyperFramesBridge
    HYPERFRAMES_AVAILABLE = True
except ImportError:
    HYPERFRAMES_AVAILABLE = False
    logging.getLogger("shortfactory.v2").warning("HyperFrames bridge not available")

logger = logging.getLogger("shortfactory.v2")


@dataclass
class ShortResult:
    """Result of a generated short."""
    plan: Optional[ContentPlan] = None
    output_path: Optional[str] = None
    subtitle_path: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    fair_use_score: float = 0.0
    risk_level: str = "unknown"
    title: str = ""
    description: str = ""
    hashtags: list[str] = field(default_factory=list)
    can_monetize: bool = False
    
    def to_dict(self):
        d = {k: v for k, v in asdict(self).items() if k != "plan"}
        if self.plan:
            d["plan"] = self.plan.to_dict()
        return d


class ShortFactoryV2:
    """Main v2 engine — autonomous short-form content factory."""
    
    def __init__(self, config: dict):
        self.config = config
        self.output_dir = Path(config.get("batch", {}).get("output_dir", "./output"))
        ensure_dir(self.output_dir)
        
        # Initialize subsystems
        self.sources = SourceManager(config)
        self.copyright_guard = CopyrightGuard(config)
        self.niche_manager = NicheManager(configs_dir=config.get("configs_dir", "./configs"))
        self.clip_manager = ClipManager(config)
        self.subtitle_gen = SubtitleGenerator(config)
        self.assembler = QuickAssembler(config)
        self.brain = Brain(config, self.sources, self.copyright_guard)
        
        # Initialize HyperFrames bridge if available
        self.hyperframes = None
        if HYPERFRAMES_AVAILABLE:
            try:
                hf_config = {
                    "compositions_dir": config.get("hyperframes", {}).get("compositions_dir", "./compositions"),
                    "output_dir": str(self.output_dir),
                }
                self.hyperframes = HyperFramesBridge(hf_config)
                logger.info("HyperFrames bridge initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize HyperFrames bridge: {e}")
    
    def run(self, niche_name: str, count: int = 5) -> list[ShortResult]:
        """Run the full autonomous pipeline for a niche."""
        niche = self.niche_manager.get_niche(niche_name)
        if not niche:
            logger.error(f"Niche '{niche_name}' not found. Available: {list(self.niche_manager.profiles.keys())}")
            return []
        
        logger.info(f"🚀 ShortFactory V2 — Niche: {niche.display_name}")
        logger.info(f"   Target: {count} shorts")
        logger.info(f"   Sources: {niche.clip_sources}")
        logger.info("=" * 50)
        
        # Step 1: Plan content
        logger.info("\n🧠 Step 1: Planning content...")
        plans = self.brain.plan_content(niche, count)
        logger.info(f"   Created {len(plans)} content plans")
        
        if not plans:
            logger.warning("No content plans generated — check sources and queries")
            return []
        
        # Step 2: Download clips
        logger.info("\n📥 Step 2: Downloading clips...")
        for plan in plans:
            if plan.clip and not plan.clip.local_path:
                path = self.sources.download(plan.clip)
                if not path:
                    logger.warning(f"   Failed to download: {plan.clip.title}")
        
        # Step 3: Process each plan
        results = []
        for i, plan in enumerate(plans):
            if not plan.clip or not plan.clip.local_path:
                logger.warning(f"⏭️ Skipping plan {i+1}: no clip file")
                continue
            
            if not Path(plan.clip.local_path).exists():
                logger.warning(f"⏭️ Skipping plan {i+1}: file not found")
                continue
            
            logger.info(f"\n🎥 Step 3.{i+1}: Processing '{plan.clip.title}'...")
            result = self._process_plan(plan)
            results.append(result)
        
        # Summary
        successful = sum(1 for r in results if r.success)
        logger.info(f"\n{'='*50}")
        logger.info(f"Pipeline complete: {successful}/{len(results)} shorts generated")
        
        # Save results
        self._save_results(results, niche_name)
        
        return results
    
    def _process_plan(self, plan: ContentPlan) -> ShortResult:
        """Process a single content plan into a short video."""
        result = ShortResult(
            plan=plan,
            fair_use_score=plan.copyright_analysis.fair_use_score,
            risk_level=plan.copyright_analysis.risk_level,
            title=plan.title_suggestion,
            description=plan.description_suggestion,
            hashtags=plan.hashtags,
            can_monetize=plan.copyright_analysis.can_monetize,
        )
        
        # Check if this niche uses HyperFrames (no clip sources)
        niche = self.niche_manager.get_niche(plan.niche_name)
        use_hyperframes = niche and not niche.clip_sources and self.hyperframes
        
        if use_hyperframes:
            return self._process_with_hyperframes(plan, result)
        
        # Traditional FFmpeg pipeline
        clip_path = plan.clip.local_path
        
        try:
            # Generate subtitles
            logger.info(f"   📝 Generating subtitles...")
            sub_result = self.subtitle_gen.generate_from_file(
                clip_path,
                str(self.output_dir / "subtitles"),
                formats=["ass"]
            )
            subtitle_path = sub_result.get("files", {}).get("ass")
            result.subtitle_path = subtitle_path
            
            # Get trending audio (if needed)
            trending_audio = None  # TODO: integrate trend audio download
            
            # Assemble the short with copyright-safe transforms
            logger.info(f"   🎬 Assembling short...")
            output = self.assembler.make_short(
                clip_path=clip_path,
                output_dir=str(self.output_dir),
                trending_audio=trending_audio,
                subtitle_path=subtitle_path,
                hook_text=plan.hook_text,
                trim_start=plan.trim_start,
                trim_end=plan.trim_end,
                max_duration=float(plan.copyright_analysis.max_duration_seconds),
            )
            
            result.output_path = output
            result.success = True
            
            # Print analysis
            analysis = plan.copyright_analysis
            logger.info(f"   ✅ Done! Fair use score: {analysis.fair_use_score:.0f}/100 "
                       f"({analysis.risk_level} risk)")
            if analysis.warnings:
                for w in analysis.warnings[:3]:
                    logger.info(f"   ⚠️  {w}")
            if not analysis.can_monetize:
                logger.info(f"   💰 Monetization: NOT RECOMMENDED")
            else:
                logger.info(f"   💰 Monetization: Likely safe")
            
        except Exception as e:
            logger.error(f"   ❌ Failed: {e}")
            result.error = str(e)
        
        return result
    
    def _process_with_hyperframes(self, plan: ContentPlan, result: ShortResult) -> ShortResult:
        """Process a plan using HyperFrames rendering."""
        try:
            logger.info(f"   🎨 Using HyperFrames rendering...")
            
            # Generate output filename
            output_filename = f"{plan.niche_name}_{timestamp_name()}.mp4"
            output_path = str(self.output_dir / output_filename)
            
            # Render via HyperFrames
            rendered_path = self.hyperframes.render_from_plan(plan, output_path)
            
            result.output_path = rendered_path
            result.success = True
            
            logger.info(f"   ✅ HyperFrames render complete: {rendered_path}")
            
        except Exception as e:
            logger.error(f"   ❌ HyperFrames render failed: {e}")
            result.error = str(e)
        
        return result
    
    def hunt_clips(self, query: str, source: str = "clipcafe",
                   download: int = 0) -> list[ClipResult]:
        """Search for clips without generating shorts."""
        logger.info(f"🔍 Hunting clips: '{query}' on {source}")
        clips = self.sources.search(query, sources=[source], limit=10)
        
        if download > 0:
            for clip in clips[:download]:
                self.sources.download(clip)
        
        return clips
    
    def _save_results(self, results: list[ShortResult], niche_name: str):
        """Save pipeline results."""
        results_file = self.output_dir / f"results_{niche_name}_{timestamp_name()}.json"
        with open(results_file, "w") as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "niche": niche_name,
                "total": len(results),
                "successful": sum(1 for r in results if r.success),
                "results": [r.to_dict() for r in results],
            }, f, indent=2)
        logger.info(f"Results saved to {results_file}")
