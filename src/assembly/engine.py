"""Video assembly engine — FFmpeg-powered video composition for short-form content."""

import json
import logging
import subprocess
import shutil
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

from ..utils.common import (
    run_ffmpeg, run_ffprobe, get_video_duration, get_video_resolution, 
    ensure_dir, timestamp_name
)
from ..overlays.composer import OverlayComposer
from ..overlays.composer import Overlay

logger = logging.getLogger("shortfactory.assembly")


@dataclass
class AssemblyRequest:
    """A single video assembly job."""
    clip_path: str
    output_path: str
    
    # Audio
    trending_audio_path: Optional[str] = None
    keep_original_audio: bool = False
    original_audio_volume: float = 0.15
    audio_fade_in: float = 0.5
    audio_fade_out: float = 1.0
    normalize_audio: bool = True
    
    # Subtitles
    subtitle_path: Optional[str] = None     # ASS or SRT file
    burn_subtitles: bool = True
    
    # Overlays
    overlays: list[Overlay] = field(default_factory=list)
    hook_text: Optional[str] = None
    watermark: Optional[str] = None
    
    # Crop / Transform
    crop_mode: str = "smart"    # smart, center, face_detect, manual
    target_width: int = 1080
    target_height: int = 1920
    fps: int = 30
    
    # Trim
    trim_start: float = 0.0
    trim_end: Optional[float] = None
    max_duration: float = 60.0
    
    # Quality
    codec: str = "libx264"
    crf: int = 23
    preset: str = "medium"


class CropEngine:
    """Handles video cropping from 16:9 → 9:16."""
    
    @staticmethod
    def center_crop(clip_width: int, clip_height: int, 
                    target_width: int, target_height: int) -> str:
        """Generate center crop FFmpeg filter."""
        # Calculate crop dimensions
        target_aspect = target_width / target_height
        source_aspect = clip_width / clip_height
        
        if source_aspect > target_aspect:
            # Source is wider — crop sides
            crop_w = int(clip_height * target_aspect)
            crop_h = clip_height
        else:
            # Source is taller — crop top/bottom
            crop_w = clip_width
            crop_h = int(clip_width / target_aspect)
        
        x = (clip_width - crop_w) // 2
        y = (clip_height - crop_h) // 2
        
        return f"crop={crop_w}:{crop_h}:{x}:{y}"
    
    @staticmethod
    def smart_crop(clip_width: int, clip_height: int,
                   target_width: int, target_height: int,
                   scene_data: Optional[dict] = None) -> str:
        """Smart crop — prefer center but can use scene analysis data."""
        # For now, use center crop with a slight offset to favor faces/subjects
        # In a real implementation, this would use face detection or scene analysis
        target_aspect = target_width / target_height
        
        if scene_data and "face_center_x" in scene_data:
            # Use face position to guide crop
            face_x = scene_data["face_center_x"] * clip_width
            crop_w = int(clip_height * target_aspect)
            x = max(0, min(int(face_x - crop_w / 2), clip_width - crop_w))
            return f"crop={crop_w}:{clip_height}:{x}:0"
        
        return CropEngine.center_crop(clip_width, clip_height, target_width, target_height)
    
    @staticmethod
    def face_detect_crop(input_path: str, target_width: int, target_height: int) -> str:
        """Use FFmpeg's face detection for smart cropping."""
        # Note: Requires FFmpeg compiled with libdnn or similar
        # Fallback to center crop if not available
        return CropEngine.center_crop(1920, 1080, target_width, target_height)


class VideoAssembler:
    """Main video assembly engine."""
    
    def __init__(self, config: dict):
        self.config = config
        self.video_config = config.get("video", {})
        self.audio_config = config.get("audio", {})
        self.crop_config = config.get("crop", {})
        self.overlay_composer = OverlayComposer(config)
    
    def assemble(self, request: AssemblyRequest) -> str:
        """Assemble a short-form video from the request."""
        logger.info(f"Assembling: {Path(request.clip_path).name}")
        
        # Validate input
        if not Path(request.clip_path).exists():
            raise FileNotFoundError(f"Clip not found: {request.clip_path}")
        
        # Get source video info
        src_width, src_height = get_video_resolution(request.clip_path)
        src_duration = get_video_duration(request.clip_path)
        logger.info(f"Source: {src_width}x{src_height}, {src_duration:.1f}s")
        
        # Determine trim
        trim_end = request.trim_end or min(src_duration, request.max_duration)
        if request.trim_start >= trim_end:
            request.trim_start = 0
        duration = trim_end - request.trim_start
        
        # Build FFmpeg command
        output_path = Path(request.output_path)
        ensure_dir(output_path.parent)
        
        cmd = self._build_command(request, src_width, src_height, duration)
        
        logger.info(f"Running FFmpeg assembly...")
        logger.debug(f"Command: {' '.join(cmd)}")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr[-1000:]}")
            raise RuntimeError(f"FFmpeg failed: {result.stderr[:500]}")
        
        if output_path.exists():
            logger.info(f"✅ Assembled: {output_path} ({duration:.1f}s)")
            return str(output_path)
        else:
            raise RuntimeError(f"Output file not created: {output_path}")
    
    def _build_command(self, req: AssemblyRequest, 
                       src_w: int, src_h: int, duration: float) -> list[str]:
        """Build the complete FFmpeg command."""
        cmd = ["ffmpeg", "-y"]
        
        # Input: video clip
        cmd.extend(["-i", req.clip_path])
        
        # Input: trending audio (if provided)
        audio_input_idx = None
        if req.trending_audio_path and Path(req.trending_audio_path).exists():
            cmd.extend(["-i", req.trending_audio_path])
            audio_input_idx = 1
        
        # Time trimming
        cmd.extend(["-ss", str(req.trim_start)])
        if req.trim_end:
            cmd.extend(["-to", str(req.trim_end)])
        
        # Build video filter chain
        vfilters = self._build_video_filters(req, src_w, src_h, duration)
        
        # Build audio filter chain
        afilters = self._build_audio_filters(req, audio_input_idx, duration)
        
        # Apply filters
        if vfilters:
            cmd.extend(["-vf", vfilters])
        if afilters:
            cmd.extend(["-af", afilters])
        
        # Audio mapping
        if audio_input_idx is not None:
            # Use trending audio as main audio
            cmd.extend(["-map", "0:v", "-map", f"{audio_input_idx}:a"])
            if req.keep_original_audio:
                # Mix original audio as background
                cmd.extend(["-map", "0:a"])
        else:
            cmd.extend(["-map", "0:v", "-map", "0:a?"])
        
        # Output settings
        cmd.extend([
            "-c:v", req.codec,
            "-crf", str(req.crf),
            "-preset", req.preset,
            "-r", str(req.fps),
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            "-pix_fmt", "yuv420p",
            str(req.output_path)
        ])
        
        return cmd
    
    def _build_video_filters(self, req: AssemblyRequest,
                              src_w: int, src_h: int, duration: float) -> str:
        """Build the video filter chain."""
        filters = []
        
        # 1. Crop to 9:16 if needed
        if src_w > src_h:
            # Horizontal video — needs cropping
            if req.crop_mode == "smart":
                crop_filter = CropEngine.smart_crop(
                    src_w, src_h, req.target_width, req.target_height
                )
            else:
                crop_filter = CropEngine.center_crop(
                    src_w, src_h, req.target_width, req.target_height
                )
            filters.append(crop_filter)
        elif src_h > src_w * (16/9) * 1.1:
            # Very tall video — might need slight crop
            pass
        
        # 2. Scale to target resolution
        filters.append(f"scale={req.target_width}:{req.target_height}:force_original_aspect_ratio=decrease")
        filters.append(f"pad={req.target_width}:{req.target_height}:(ow-iw)/2:(oh-ih)/2:black")
        
        # 3. Burn in subtitles
        if req.subtitle_path and req.burn_subtitles:
            sub_path = str(Path(req.subtitle_path).resolve())
            # Escape special characters in path for FFmpeg
            escaped_path = sub_path.replace("\\", "\\\\\\\\").replace(":", "\\\\:")
            filters.append(f"ass='{escaped_path}'")
        
        # 4. Add overlays
        overlays = list(req.overlays)
        
        # Add default overlays if none specified
        if not overlays:
            overlays = self.overlay_composer.build_default_overlays(
                duration, hook_text=req.hook_text, watermark=req.watermark
            )
        
        for overlay in overlays:
            if hasattr(overlay, 'to_ffmpeg_drawtext'):
                filters.append(overlay.to_ffmpeg_drawtext(req.target_width, req.target_height))
            elif hasattr(overlay, 'to_ffmpeg_drawbox'):
                filters.append(overlay.to_ffmpeg_drawbox(duration))
        
        return ",".join(filters) if filters else ""
    
    def _build_audio_filters(self, req: AssemblyRequest,
                              audio_input_idx: Optional[int], 
                              duration: float) -> str:
        """Build the audio filter chain."""
        filters = []
        
        # Normalize audio
        if req.normalize_audio:
            filters.append("loudnorm=I=-14:TP=-1:LRA=11")
        
        # Fade effects
        fade_in = req.audio_fade_in
        fade_out = req.audio_fade_out
        
        if fade_in > 0:
            filters.append(f"afade=t=in:st=0:d={fade_in}")
        if fade_out > 0 and duration > fade_out:
            filters.append(f"afade=t=out:st={duration - fade_out}:d={fade_out}")
        
        return ",".join(filters) if filters else ""


class QuickAssembler:
    """Simplified assembler for quick one-liner video generation."""
    
    def __init__(self, config: dict):
        self.config = config
        self.assembler = VideoAssembler(config)
    
    def make_short(self, 
                   clip_path: str,
                   output_dir: str = "./output",
                   trending_audio: Optional[str] = None,
                   hook_text: Optional[str] = None,
                   watermark: Optional[str] = None,
                   subtitle_path: Optional[str] = None,
                   trim_start: float = 0,
                   trim_end: Optional[float] = None,
                   max_duration: float = 60) -> str:
        """Quick-create a short video."""
        clip_name = Path(clip_path).stem
        output_name = f"{clip_name}_short_{timestamp_name()}.mp4"
        output_path = str(Path(output_dir) / output_name)
        
        request = AssemblyRequest(
            clip_path=clip_path,
            output_path=output_path,
            trending_audio_path=trending_audio,
            subtitle_path=subtitle_path,
            hook_text=hook_text,
            watermark=watermark,
            trim_start=trim_start,
            trim_end=trim_end,
            max_duration=max_duration,
            target_width=self.config.get("video", {}).get("width", 1080),
            target_height=self.config.get("video", {}).get("height", 1920),
            fps=self.config.get("video", {}).get("fps", 30),
            codec=self.config.get("video", {}).get("codec", "libx264"),
            crf=self.config.get("video", {}).get("crf", 23),
            preset=self.config.get("video", {}).get("preset", "medium"),
        )
        
        return self.assembler.assemble(request)
    
    def make_batch(self, clip_paths: list[str], output_dir: str = "./output",
                   **kwargs) -> list[str]:
        """Batch-create shorts from multiple clips."""
        results = []
        for clip_path in clip_paths:
            try:
                output = self.make_short(clip_path, output_dir, **kwargs)
                results.append(output)
            except Exception as e:
                logger.error(f"Failed to process {clip_path}: {e}")
        return results
