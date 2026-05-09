"""Overlay system - dynamic visual elements for short-form videos."""

import json
import logging
import math
import random
import subprocess
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

logger = logging.getLogger("shortfactory.overlays")


@dataclass
class Overlay:
    """Base overlay element."""
    type: str = ""
    start_time: float = 0.0
    end_time: float = 0.0
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    opacity: float = 1.0
    animation: str = "none"    # none, fade_in, fade_out, slide_up, bounce, pop
    z_index: int = 0
    
    def to_dict(self):
        from dataclasses import asdict
        return asdict(self)


@dataclass
class TextOverlay(Overlay):
    """Text overlay with styling."""
    type: str = "text"
    text: str = ""
    font: str = "Arial-Bold"
    font_size: int = 36
    color: str = "#FFFFFF"
    stroke_color: str = "#000000"
    stroke_width: int = 2
    max_width: int = 900

    def to_ffmpeg_drawtext(self, video_width: int, video_height: int) -> str:
        """Generate FFmpeg drawtext filter."""
        # Escape special characters for FFmpeg
        escaped_text = self.text.replace("'", "\\'").replace(":", "\\:").replace("%", "\\%")

        # Position
        if self.x == 0:
            x_pos = f"(w-text_w)/2"
        else:
            x_pos = str(self.x)

        if self.y == 0:
            y_pos = f"h*0.15"  # Default to top third
        else:
            y_pos = str(self.y)

        alpha = self.opacity
        if alpha < 1.0:
            alpha_expr = f":alpha={alpha}"
        else:
            alpha_expr = ""

        filter_str = (
            f"drawtext=text='{escaped_text}':"
            f"fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
            f"fontsize={self.font_size}:"
            f"fontcolor={self.color}@{self.opacity}:"
            f"borderw={self.stroke_width}:"
            f"bordercolor={self.stroke_color}:"
            f"x={x_pos}:y={y_pos}"
            f"{alpha_expr}"
        )

        # Add fade enable expression based on timing
        if self.animation == "fade_in":
            filter_str += f":enable='between(t,{self.start_time},{self.end_time})'"
        else:
            filter_str += f":enable='between(t,{self.start_time},{self.end_time})'"

        return filter_str


@dataclass
class ProgressBarOverlay(Overlay):
    """Animated progress bar overlay."""
    type: str = "progress_bar"
    color: str = "#FF0050"
    bar_height: int = 4
    position: str = "top"     # top or bottom

    def to_ffmpeg_drawbox(self, video_duration: float) -> str:
        """Generate FFmpeg drawbox filter for progress bar."""
        # Dynamic width based on progress
        w_expr = f"w*(t/{video_duration})"

        if self.position == "top":
            y_pos = 0
        else:
            y_pos = f"h-{self.height}"

        return (
            f"drawbox=x=0:y={y_pos}:w={w_expr}:h={self.bar_height}:"
            f"color={self.color}@{self.opacity}:t=fill"
            f":enable='gte(t,{self.start_time})'"
        )


@dataclass
class WatermarkOverlay(Overlay):
    """Watermark text overlay."""
    type: str = "watermark"
    text: str = "@yourusername"
    font_size: int = 24
    color: str = "#FFFFFF"
    opacity: float = 0.5
    position: str = "bottom_right"

    def to_ffmpeg_drawtext(self, video_width: int, video_height: int) -> str:
        escaped = self.text.replace("'", "\\'").replace(":", "\\:")

        if self.position == "bottom_right":
            x_pos = f"w-text_w-30"
            y_pos = f"h-120"
        elif self.position == "bottom_left":
            x_pos = "30"
            y_pos = f"h-120"
        else:
            x_pos = f"(w-text_w)/2"
            y_pos = f"h-120"

        return (
            f"drawtext=text='{escaped}':"
            f"fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:"
            f"fontsize={self.font_size}:"
            f"fontcolor={self.color}@{self.opacity}:"
            f"x={x_pos}:y={y_pos}"
            f":enable='between(t,{self.start_time},{self.end_time})'"
        )


@dataclass
class EmojiOverlay(Overlay):
    """Emoji reaction overlay."""
    type: str = "emoji"
    emoji: str = "🔥"
    size: int = 80
    bounce: bool = True

    def to_png_path(self, templates_dir: str = "./templates") -> Optional[str]:
        """Convert emoji to PNG for FFmpeg overlay."""
        # Check if we have a pre-rendered version
        emoji_dir = Path(templates_dir) / "emoji"
        emoji_dir.mkdir(parents=True, exist_ok=True)

        safe_name = f"emoji_{ord(self.emoji[0])}.png"
        png_path = emoji_dir / safe_name

        if png_path.exists():
            return str(png_path)

        # Generate emoji PNG using Pillow if available
        try:
            from PIL import Image, ImageDraw, ImageFont

            img = Image.new("RGBA", (self.size * 2, self.size * 2), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # Try to use a font that supports emoji
            font_size = int(self.size * 1.5)
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", font_size)
            except (OSError, IOError):
                try:
                    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
                except (OSError, IOError):
                    font = ImageFont.load_default()

            bbox = draw.textbbox((0, 0), self.emoji, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            x = (self.size * 2 - text_w) // 2
            y = (self.size * 2 - text_h) // 2
            draw.text((x, y), self.emoji, font=font, embedded_color=True)

            img.save(png_path)
            return str(png_path)
        except ImportError:
            logger.warning("Pillow not available for emoji rendering")
            return None


class OverlayComposer:
    """Composes multiple overlays into FFmpeg filter chains."""

    def __init__(self, config: dict):
        self.config = config.get("overlays", {})
        self.video_width = config.get("video", {}).get("width", 1080)
        self.video_height = config.get("video", {}).get("height", 1920)

    def create_hook_text(self, text: str, duration: float = 5.0) -> TextOverlay:
        """Create a hook text overlay for the beginning of a video."""
        hook_config = self.config.get("hook_text", {})
        return TextOverlay(
            text=text,
            start_time=0,
            end_time=duration,
            font_size=hook_config.get("font_size", 36),
            color=hook_config.get("color", "#FFFFFF"),
            stroke_color=hook_config.get("stroke_color", "#000000"),
            stroke_width=hook_config.get("stroke_width", 2),
            opacity=1.0,
            animation="fade_in",
        )

    def create_progress_bar(self, video_duration: float) -> ProgressBarOverlay:
        """Create a progress bar overlay."""
        pb_config = self.config.get("progress_bar", {})
        return ProgressBarOverlay(
            start_time=0,
            end_time=video_duration,
            color=pb_config.get("color", "#FF0050"),
            bar_height=pb_config.get("height", 4),
            position=pb_config.get("position", "top"),
            opacity=0.9,
        )

    def create_watermark(self, text: str, video_duration: float) -> WatermarkOverlay:
        """Create a watermark overlay."""
        wm_config = self.config.get("watermark", {})
        return WatermarkOverlay(
            text=text,
            start_time=0,
            end_time=video_duration,
            font_size=wm_config.get("font_size", 24),
            color=wm_config.get("color", "#FFFFFF"),
            opacity=wm_config.get("opacity", 0.5),
            position=wm_config.get("position", "bottom_right"),
        )

    def create_emoji_reactions(self, duration: float,
                                emojis: list[str] = None) -> list[EmojiOverlay]:
        """Create timed emoji reactions throughout the video."""
        emoji_config = self.config.get("emoji_reactions", {})
        emojis = emojis or emoji_config.get("emoji", ["🔥", "😱", "💀"])
        size = emoji_config.get("size", 80)

        overlays = []
        # Place emojis at random intervals
        num_emojis = min(len(emojis), int(duration / 5))
        intervals = sorted(random.sample(
            range(int(duration * 2)), num_emojis
        )) if duration > 5 else [0]

        for i, time_cs in enumerate(intervals[:num_emojis]):
            emoji = emojis[i % len(emojis)]
            start = time_cs / 2.0
            overlays.append(EmojiOverlay(
                emoji=emoji,
                start_time=start,
                end_time=min(start + 2.0, duration),
                x=random.randint(100, self.video_width - 200),
                y=random.randint(200, self.video_height - 400),
                size=size,
                bounce=True,
            ))

        return overlays

    def build_default_overlays(self, video_duration: float,
                                hook_text: Optional[str] = None,
                                watermark: Optional[str] = None) -> list[Overlay]:
        """Build the default set of overlays based on config."""
        overlays = []

        enabled_types = self.config.get("types", [])

        if "progress_bar" in enabled_types:
            overlays.append(self.create_progress_bar(video_duration))

        if "hook_text" in enabled_types and hook_text:
            duration = self.config.get("hook_text", {}).get("duration", 5)
            overlays.append(self.create_hook_text(hook_text, duration))

        if "watermark" in enabled_types and watermark:
            overlays.append(self.create_watermark(watermark, video_duration))

        if "emoji_reactions" in enabled_types and self.config.get("emoji_reactions", {}).get("enabled", False):
            overlays.extend(self.create_emoji_reactions(video_duration))

        return overlays

    def to_ffmpeg_filters(self, overlays: list[Overlay],
                          video_duration: float) -> list[str]:
        """Convert overlays to FFmpeg filter strings."""
        filters = []

        for overlay in overlays:
            if isinstance(overlay, TextOverlay):
                filters.append(overlay.to_ffmpeg_drawtext(self.video_width, self.video_height))
            elif isinstance(overlay, ProgressBarOverlay):
                filters.append(overlay.to_ffmpeg_drawbox(video_duration))
            elif isinstance(overlay, WatermarkOverlay):
                filters.append(overlay.to_ffmpeg_drawtext(self.video_width, self.video_height))
            elif isinstance(overlay, EmojiOverlay):
                # Emoji overlays need PNG files - skip if can't generate
                png = overlay.to_png_path()
                if png:
                    filters.append(
                        f"[1:v]scale={overlay.size}:-1[emoji];"
                        f"[0:v][emoji]overlay={overlay.x}:{overlay.y}"
                        f":enable='between(t,{overlay.start_time},{overlay.end_time})'"
                    )

        return [f for f in filters if f]
