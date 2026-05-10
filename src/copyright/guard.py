"""Copyright Guard — ensures output content follows fair-use best practices.

⚠️ DISCLAIMER: This does NOT provide legal advice. Fair use is determined by courts
on a case-by-case basis. This module applies technical transforms that successful
channels use, but cannot guarantee protection from copyright claims.

The four factors of fair use:
1. Purpose and character (transformative > derivative)
2. Nature of the copyrighted work
3. Amount and substantiality used
4. Effect on the market for the original
"""

import logging
from dataclasses import dataclass, field, asdict
from typing import Optional

logger = logging.getLogger("shortfactory.copyright")


@dataclass
class CopyrightAnalysis:
    """Analysis of a clip's copyright risk and transform requirements."""
    source_license: str        # copyright, cc_by, cc0, royalty_free, user_generated
    fair_use_score: float      # 0-100 (higher = more transformative)
    risk_level: str            # low, medium, high, critical
    required_transforms: list[str] = field(default_factory=list)
    recommended_transforms: list[str] = field(default_factory=list)
    max_duration_seconds: int = 30
    warnings: list[str] = field(default_factory=list)
    can_monetize: bool = False
    monetization_notes: list[str] = field(default_factory=list)
    
    def to_dict(self):
        return asdict(self)


class TransformRule:
    """A specific transform rule to apply to a clip."""
    
    def __init__(self, name: str, category: str, description: str,
                 ff_args: list[str], risk_reduction: int,
                 required: bool = False):
        self.name = name
        self.category = category  # visual, audio, editorial
        self.description = description
        self.ff_args = ff_args        # FFmpeg filter arguments
        self.risk_reduction = risk_reduction  # Points added to fair use score
        self.required = required


# Pre-defined transforms organized by category
TRANSFORMS = {
    # === VISUAL TRANSFORMS ===
    "crop_zoom": TransformRule(
        "crop_zoom", "visual",
        "Zoom into a portion of the frame (not the full original framing)",
        [],  # Applied dynamically based on source resolution
        risk_reduction=5,
    ),
    "mirror_horizontal": TransformRule(
        "mirror_horizontal", "visual",
        "Horizontally flip the video",
        ["hflip"],
        risk_reduction=3,
    ),
    "speed_change": TransformRule(
        "speed_change", "visual",
        "Slightly alter playback speed (5-15%)",
        [],  # Applied dynamically
        risk_reduction=5,
    ),
    "color_shift": TransformRule(
        "color_shift", "visual",
        "Adjust brightness/contrast/saturation",
        ["eq=brightness=0.05:contrast=1.1:saturation=1.1"],
        risk_reduction=3,
    ),
    "vignette": TransformRule(
        "vignette", "visual",
        "Add vignette effect",
        ["vignette=angle=0.3"],
        risk_reduction=2,
    ),
    "blur_background": TransformRule(
        "blur_background", "visual",
        "Add blurred letterboxing/pillarboxing",
        [],  # Complex - applied in assembly
        risk_reduction=5,
    ),
    "picture_in_picture": TransformRule(
        "picture_in_picture", "visual",
        "Show clip in a smaller frame with background",
        [],  # Applied in assembly
        risk_reduction=8,
    ),
    
    # === AUDIO TRANSFORMS ===
    "replace_audio": TransformRule(
        "replace_audio", "audio",
        "Replace original audio entirely with trending/licensed music",
        [],  # Applied in assembly
        risk_reduction=15,
        required=False,
    ),
    "lower_original_volume": TransformRule(
        "lower_original_volume", "audio",
        "Lower original audio to 10-20% volume",
        [],  # Applied in assembly
        risk_reduction=5,
    ),
    "pitch_shift": TransformRule(
        "pitch_shift", "audio",
        "Slightly shift pitch of original audio",
        ["asetrate=44100*1.05,aresample=44100"],
        risk_reduction=5,
    ),
    "add_commentary_layer": TransformRule(
        "add_commentary_layer", "audio",
        "Add a voiceover/commentary audio track",
        [],  # External audio file needed
        risk_reduction=20,
    ),
    "mute_music_keep_dialogue": TransformRule(
        "mute_music_keep_dialogue", "audio",
        "Remove background music, keep only dialogue",
        [],  # Requires source separation
        risk_reduction=10,
    ),
    
    # === EDITORIAL TRANSFORMS ===
    "add_subtitles": TransformRule(
        "add_subtitles", "editorial",
        "Add animated subtitles/captions",
        [],  # Applied in assembly
        risk_reduction=8,
        required=True,
    ),
    "add_hook_text": TransformRule(
        "add_hook_text", "editorial",
        "Add attention-grabbing hook text overlay",
        [],  # Applied in assembly
        risk_reduction=5,
    ),
    "add_progress_bar": TransformRule(
        "add_progress_bar", "editorial",
        "Add progress bar overlay",
        [],  # Applied in assembly
        risk_reduction=3,
    ),
    "add_watermark": TransformRule(
        "add_watermark", "editorial",
        "Add channel watermark",
        [],  # Applied in assembly
        risk_reduction=3,
    ),
    "trim_to_highlight": TransformRule(
        "trim_to_highlight", "editorial",
        "Trim to only the most impactful moment (5-15s)",
        [],  # Applied in assembly
        risk_reduction=10,
    ),
    "reorder_clips": TransformRule(
        "reorder_clips", "editorial",
        "Reorder clips to create new narrative",
        [],  # Applied in assembly
        risk_reduction=12,
    ),
}


class CopyrightGuard:
    """Analyzes clips and determines required transforms for fair-use compliance."""
    
    # Platform-specific rules
    PLATFORM_RULES = {
        "tiktok": {
            "max_safe_duration": 30,
            "content_id_system": "weak",  # TikTok has no robust Content ID for video
            "music_detection": "strong",
            "transformative_required": "medium",
        },
        "youtube_shorts": {
            "max_safe_duration": 15,
            "content_id_system": "strong",  # YouTube Content ID
            "music_detection": "strong",
            "transformative_required": "high",
        },
        "instagram_reels": {
            "max_safe_duration": 20,
            "content_id_system": "medium",
            "music_detection": "strong",
            "transformative_required": "medium",
        },
    }
    
    def __init__(self, config: dict):
        self.config = config.get("copyright", {})
        self.platform = config.get("platform", "tiktok")
        self.strict_mode = self.config.get("strict_mode", True)
        self.target_fair_use_score = self.config.get("target_fair_use_score", 60)
    
    def analyze(self, clip_duration: float, source_license: str = "copyright",
                has_commentary: bool = False, has_narration: bool = False,
                clip_is_stock: bool = False) -> CopyrightAnalysis:
        """Analyze a clip and determine copyright risk + required transforms."""
        
        analysis = CopyrightAnalysis(
            source_license=source_license,
            fair_use_score=0.0,
            risk_level="high",
            max_duration_seconds=30,
        )
        
        # === Factor 1: Source License ===
        if source_license == "cc0":
            analysis.fair_use_score += 40
            analysis.risk_level = "low"
            analysis.can_monetize = True
            analysis.monetization_notes.append("CC0 content — free to use commercially")
            analysis.warnings.append("Verify CC0 status — some stock sites mislabel")
            
        elif source_license == "cc_by":
            analysis.fair_use_score += 30
            analysis.risk_level = "low"
            analysis.can_monetize = True
            analysis.monetization_notes.append("CC-BY content — attribution required")
            analysis.required_transforms.append("add_watermark")  # Attribution
            
        elif source_license == "royalty_free":
            analysis.fair_use_score += 25
            analysis.risk_level = "low"
            analysis.can_monetize = True
            
        elif source_license == "user_generated":
            analysis.fair_use_score += 20
            analysis.risk_level = "medium"
            analysis.monetization_notes.append("User-generated — may have game copyright issues")
            analysis.warnings.append("Gameplay footage: game publisher may claim copyright")
            
        elif source_license == "copyright":
            analysis.fair_use_score += 0
            analysis.risk_level = "high"
            analysis.warnings.append("Copyrighted content — requires strong transformative use")
            
            if clip_duration > 30:
                analysis.risk_level = "critical"
                analysis.warnings.append(f"Clip is {clip_duration:.0f}s — keep under 15s for safety")
                analysis.max_duration_seconds = 15
            elif clip_duration > 15:
                analysis.warnings.append("Keep clip under 15s for best fair use defense")
                analysis.max_duration_seconds = 15
            else:
                analysis.max_duration_seconds = min(int(clip_duration), 30)
        
        # === Factor 2: Commentary/Original Content ===
        if has_commentary:
            analysis.fair_use_score += 25
            analysis.required_transforms.append("add_commentary_layer")
            analysis.can_monetize = True
            analysis.monetization_notes.append("Commentary adds strong transformative value")
        
        if has_narration:
            analysis.fair_use_score += 15
            analysis.can_monetize = True
        
        # === Factor 3: Required Transforms for Copyrighted Content ===
        if source_license == "copyright":
            # MUST have these
            analysis.required_transforms.extend([
                "add_subtitles",
                "trim_to_highlight",
            ])
            analysis.fair_use_score += 10  # Subtitles + trimming add value
            
            # RECOMMENDED transforms
            analysis.recommended_transforms.extend([
                "replace_audio",
                "crop_zoom",
                "speed_change",
                "color_shift",
                "add_hook_text",
                "add_progress_bar",
            ])
        
        # === Factor 4: Platform-Specific Adjustments ===
        platform_rules = self.PLATFORM_RULES.get(self.platform, {})
        
        if platform_rules.get("content_id_system") == "strong":
            # YouTube — need more transforms
            if source_license == "copyright":
                analysis.required_transforms.extend([
                    "color_shift",
                    "speed_change",
                ])
                analysis.recommended_transforms.extend([
                    "mirror_horizontal",
                    "blur_background",
                    "lower_original_volume",
                ])
                analysis.warnings.append(
                    "YouTube has strong Content ID — apply multiple visual transforms"
                )
                analysis.max_duration_seconds = min(analysis.max_duration_seconds, 15)
        
        # === Calculate Final Score ===
        # Add points for recommended transforms that will be applied
        transform_score = len(analysis.recommended_transforms) * 3
        analysis.fair_use_score = min(100, analysis.fair_use_score + transform_score)
        
        # Determine risk level from score
        if source_license in ("cc0", "royalty_free"):
            if analysis.fair_use_score >= 70:
                analysis.risk_level = "low"
            elif analysis.fair_use_score >= 50:
                analysis.risk_level = "low"
            else:
                analysis.risk_level = "low"  # CC0/royalty-free is inherently low risk
            analysis.can_monetize = True
        elif analysis.fair_use_score >= 70:
            analysis.risk_level = "low"
        elif analysis.fair_use_score >= 50:
            analysis.risk_level = "medium"
        elif analysis.fair_use_score >= 30:
            analysis.risk_level = "high"
        else:
            analysis.risk_level = "critical"
        
        # Strict mode: require higher threshold
        if self.strict_mode and analysis.fair_use_score < self.target_fair_use_score:
            analysis.warnings.append(
                f"Fair use score ({analysis.fair_use_score:.0f}) below target "
                f"({self.target_fair_use_score}) — apply more transforms or add commentary"
            )
        
        # Monetization assessment
        if source_license == "copyright" and not has_commentary and not has_narration:
            analysis.can_monetize = False
            analysis.monetization_notes.append(
                "Copyrighted clips without commentary are unlikely to be monetizable. "
                "YouTube's July 2025 policy targets 'inauthentic' mass-produced content."
            )
        
        if analysis.risk_level in ("high", "critical"):
            analysis.can_monetize = False
            analysis.monetization_notes.append(
                "High copyright risk — monetization not recommended without transformative content"
            )
        
        return analysis
    
    def get_ffmpeg_transforms(self, analysis: CopyrightAnalysis) -> list[str]:
        """Get the FFmpeg filter arguments for all required + recommended transforms."""
        filters = []
        applied = set()
        
        for transform_name in analysis.required_transforms + analysis.recommended_transforms:
            if transform_name in applied:
                continue
            applied.add(transform_name)
            
            rule = TRANSFORMS.get(transform_name)
            if rule and rule.ff_args:
                filters.extend(rule.ff_args)
        
        return filters
    
    def get_transform_list(self, analysis: CopyrightAnalysis) -> list[dict]:
        """Get human-readable list of transforms to apply."""
        transforms = []
        for name in analysis.required_transforms:
            rule = TRANSFORMS.get(name)
            if rule:
                transforms.append({
                    "name": name,
                    "required": True,
                    "description": rule.description,
                    "category": rule.category,
                    "risk_reduction": f"+{rule.risk_reduction} points",
                })
        for name in analysis.recommended_transforms:
            rule = TRANSFORMS.get(name)
            if rule:
                transforms.append({
                    "name": name,
                    "required": False,
                    "description": rule.description,
                    "category": rule.category,
                    "risk_reduction": f"+{rule.risk_reduction} points",
                })
        return transforms
