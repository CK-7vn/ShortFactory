"""Shared utilities for ShortFactory."""

import os
import json
import logging
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional, Any

import yaml


def load_config(config_path: Optional[str] = None) -> dict:
    """Load configuration from YAML file with defaults."""
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "configs" / "default.yaml"
    
    config_path = Path(config_path)
    if config_path.exists():
        with open(config_path) as f:
            return yaml.safe_load(f)
    return get_default_config()


def get_default_config() -> dict:
    """Return default configuration."""
    return load_config(str(Path(__file__).parent.parent.parent / "configs" / "default.yaml"))


def setup_logging(level: str = "INFO", log_file: Optional[str] = None, console: bool = True):
    """Configure logging."""
    if isinstance(level, bool):
        level = "DEBUG" if level else "INFO"
    handlers = []
    if console:
        handlers.append(logging.StreamHandler())
    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file))
    
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers
    )
    return logging.getLogger("shortfactory")


def run_ffmpeg(args: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    """Run an FFmpeg command with error handling."""
    cmd = ["ffmpeg", "-y"] + args
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {result.stderr[:500]}")
    return result


def run_ffprobe(filepath: str) -> dict:
    """Get video file metadata via ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(filepath)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFprobe error: {result.stderr[:500]}")
    return json.loads(result.stdout)


def get_video_duration(filepath: str) -> float:
    """Get video duration in seconds."""
    info = run_ffprobe(filepath)
    return float(info["format"]["duration"])


def get_video_resolution(filepath: str) -> tuple[int, int]:
    """Get video resolution as (width, height)."""
    info = run_ffprobe(filepath)
    for stream in info["streams"]:
        if stream["codec_type"] == "video":
            return int(stream["width"]), int(stream["height"])
    raise ValueError(f"No video stream found in {filepath}")


def format_timestamp(seconds: float) -> str:
    """Format seconds to ASS timestamp format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds to SRT timestamp format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ensure_dir(path: str | Path) -> Path:
    """Ensure directory exists and return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def timestamp_name() -> str:
    """Generate a timestamp-based string for file naming."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def check_ffmpeg() -> bool:
    """Check if FFmpeg is available."""
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=5)
        return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def check_whisper() -> bool:
    """Check if Whisper is available."""
    try:
        import whisper
        return True
    except ImportError:
        try:
            from faster_whisper import WhisperModel
            return True
        except ImportError:
            return False


class ClipDatabase:
    """Simple JSON-based clip database."""
    
    def __init__(self, db_path: str = "./clip_database.json"):
        self.db_path = Path(db_path)
        self.data = self._load()
    
    def _load(self) -> dict:
        if self.db_path.exists():
            with open(self.db_path) as f:
                return json.load(f)
        return {"clips": {}}
    
    def save(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.db_path, "w") as f:
            json.dump(self.data, f, indent=2)
    
    def add_clip(self, path: str, metadata: dict):
        key = str(path)
        self.data["clips"][key] = {
            "path": key,
            "added": datetime.now().isoformat(),
            **metadata
        }
        self.save()
    
    def get_clip(self, path: str) -> Optional[dict]:
        return self.data["clips"].get(str(path))
    
    def search(self, **kwargs) -> list[dict]:
        results = []
        for clip in self.data["clips"].values():
            match = True
            for key, value in kwargs.items():
                clip_val = clip.get(key)
                if isinstance(value, list):
                    if not any(v in str(clip_val) for v in value):
                        match = False
                elif str(value).lower() not in str(clip_val).lower():
                    match = False
            if match:
                results.append(clip)
        return results
    
    def list_clips(self) -> list[dict]:
        return list(self.data["clips"].values())
    
    def remove_clip(self, path: str):
        key = str(path)
        if key in self.data["clips"]:
            del self.data["clips"][key]
            self.save()
