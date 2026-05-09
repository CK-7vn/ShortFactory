"""Clip database manager — index, tag, and search movie/video clips."""

import json
import logging
import hashlib
import subprocess
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime

from ..utils.common import run_ffprobe, get_video_duration, get_video_resolution, ensure_dir

logger = logging.getLogger("shortfactory.clips")


@dataclass
class ClipInfo:
    """Metadata for a single video clip."""
    path: str
    filename: str
    title: str = ""
    source: str = ""              # Movie name, show, etc.
    width: int = 0
    height: int = 0
    duration: float = 0.0
    fps: float = 0.0
    codec: str = ""
    file_size: int = 0
    file_hash: str = ""
    
    # AI-generated tags
    mood: list[str] = field(default_factory=list)        # dramatic, funny, tense, romantic, etc.
    genre: list[str] = field(default_factory=list)        # action, comedy, horror, etc.
    characters: list[str] = field(default_factory=list)
    dialogue_keywords: list[str] = field(default_factory=list)
    scene_type: list[str] = field(default_factory=list)   # dialogue, action, montage, reaction
    content_flags: list[str] = field(default_factory=list) # violence, language, etc.
    
    # Processing metadata
    thumbnail_path: Optional[str] = None
    transcript: Optional[str] = None
    added: str = field(default_factory=lambda: datetime.now().isoformat())
    last_processed: Optional[str] = None
    
    def to_dict(self):
        return asdict(self)
    
    @property
    def is_vertical(self) -> bool:
        return self.height > self.width
    
    @property
    def aspect_ratio(self) -> float:
        return self.width / self.height if self.height else 0


class ClipManager:
    """Manages the clip database — indexing, tagging, searching."""
    
    def __init__(self, config: dict):
        self.config = config.get("clips", {})
        self.db_path = Path(self.config.get("database", "./clip_database.json"))
        self.source_dir = Path(self.config.get("source_dir", "./clips"))
        self.supported = self.config.get("supported_formats", [".mp4", ".mkv", ".avi", ".mov", ".webm"])
        self.clips: dict[str, ClipInfo] = {}
        self._load_db()
    
    def _load_db(self):
        """Load clip database from JSON."""
        if self.db_path.exists():
            with open(self.db_path) as f:
                data = json.load(f)
            for key, clip_data in data.get("clips", {}).items():
                self.clips[key] = ClipInfo(**clip_data)
            logger.info(f"Loaded {len(self.clips)} clips from database")
    
    def _save_db(self):
        """Save clip database to JSON."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        data = {"clips": {k: v.to_dict() for k, v in self.clips.items()}}
        with open(self.db_path, "w") as f:
            json.dump(data, f, indent=2)
    
    def _probe_clip(self, filepath: Path) -> dict:
        """Extract technical metadata from a video file."""
        try:
            info = run_ffprobe(str(filepath))
            video_stream = None
            for s in info.get("streams", []):
                if s["codec_type"] == "video":
                    video_stream = s
                    break
            
            if not video_stream:
                return {}
            
            return {
                "width": int(video_stream.get("width", 0)),
                "height": int(video_stream.get("height", 0)),
                "codec": video_stream.get("codec_name", ""),
                "fps": eval(video_stream.get("r_frame_rate", "0/1")) if "/" in str(video_stream.get("r_frame_rate", "0")) else float(video_stream.get("r_frame_rate", 0)),
                "duration": float(info.get("format", {}).get("duration", 0)),
                "file_size": int(info.get("format", {}).get("size", 0)),
            }
        except Exception as e:
            logger.warning(f"Failed to probe {filepath}: {e}")
            return {}
    
    def _compute_hash(self, filepath: Path) -> str:
        """Compute MD5 hash of file (first 10MB for speed)."""
        h = hashlib.md5()
        with open(filepath, "rb") as f:
            for _ in range(10 * 1024 * 1024 // 8192):  # Read first 10MB
                chunk = f.read(8192)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    
    def _generate_thumbnail(self, filepath: Path, clip_info: ClipInfo) -> Optional[str]:
        """Generate a thumbnail image for a clip."""
        thumb_dir = self.source_dir / ".thumbnails"
        ensure_dir(thumb_dir)
        thumb_path = thumb_dir / f"{filepath.stem}_thumb.jpg"
        
        if thumb_path.exists():
            clip_info.thumbnail_path = str(thumb_path)
            return str(thumb_path)
        
        try:
            # Grab frame at 25% of duration
            time_pos = clip_info.duration * 0.25 if clip_info.duration > 0 else 1
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(time_pos),
                "-i", str(filepath),
                "-vframes", "1",
                "-q:v", "2",
                str(thumb_path)
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=30)
            if result.returncode == 0:
                clip_info.thumbnail_path = str(thumb_path)
                return str(thumb_path)
        except Exception as e:
            logger.warning(f"Thumbnail generation failed for {filepath}: {e}")
        
        return None
    
    def index_clip(self, filepath: str | Path, tags: Optional[dict] = None) -> ClipInfo:
        """Index a single clip into the database."""
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Clip not found: {filepath}")
        
        key = str(filepath.resolve())
        
        # Check if already indexed (by hash for moved files)
        file_hash = self._compute_hash(filepath)
        existing = self.clips.get(key)
        if existing and existing.file_hash == file_hash:
            logger.debug(f"Clip already indexed: {filepath.name}")
            if tags:
                self._apply_tags(existing, tags)
                self._save_db()
            return existing
        
        # Probe the file
        probe_data = self._probe_clip(filepath)
        
        clip = ClipInfo(
            path=key,
            filename=filepath.name,
            title=filepath.stem,
            file_hash=file_hash,
            **probe_data
        )
        
        # Generate thumbnail
        if self.config.get("thumbnail_size"):
            self._generate_thumbnail(filepath, clip)
        
        # Apply tags if provided
        if tags:
            self._apply_tags(clip, tags)
        
        # Auto-tag based on filename
        if self.config.get("auto_tag", True):
            self._auto_tag(clip)
        
        self.clips[key] = clip
        self._save_db()
        logger.info(f"Indexed clip: {filepath.name} ({clip.duration:.1f}s, {clip.width}x{clip.height})")
        return clip
    
    def index_directory(self, directory: Optional[str | Path] = None) -> list[ClipInfo]:
        """Index all video clips in a directory (recursive)."""
        directory = Path(directory or self.source_dir)
        if not directory.exists():
            logger.error(f"Source directory not found: {directory}")
            return []
        
        indexed = []
        for ext in self.supported:
            for filepath in directory.rglob(f"*{ext}"):
                try:
                    clip = self.index_clip(filepath)
                    indexed.append(clip)
                except Exception as e:
                    logger.error(f"Failed to index {filepath}: {e}")
        
        logger.info(f"Indexed {len(indexed)} clips from {directory}")
        return indexed
    
    def _auto_tag(self, clip: ClipInfo):
        """Auto-tag a clip based on filename heuristics."""
        name = clip.filename.lower()
        
        # Mood detection from filename
        mood_map = {
            "dramatic": ["drama", "intense", "serious", "dramatic"],
            "funny": ["funny", "comedy", "laugh", "hilarious", "blooper"],
            "action": ["fight", "chase", "explosion", "action", "battle"],
            "romantic": ["love", "romance", "kiss", "romantic", "wedding"],
            "scary": ["horror", "scary", "creepy", "terror", "nightmare"],
            "sad": ["sad", "cry", "death", "funeral", "loss", "tears"],
            "tense": ["tense", "suspense", "thriller", "sneak"],
            "happy": ["happy", "joy", "celebrate", "victory", "win"],
            "epic": ["epic", "climax", "finale", "showdown"],
        }
        for mood, keywords in mood_map.items():
            if any(kw in name for kw in keywords):
                clip.mood.append(mood)
        
        # Genre detection
        genre_map = {
            "action": ["action", "fight", "shoot", "war"],
            "comedy": ["comedy", "funny", "sitcom"],
            "horror": ["horror", "scary", "thriller"],
            "scifi": ["scifi", "sci-fi", "space", "alien", "future"],
            "drama": ["drama", "serious"],
            "romance": ["romance", "love", "rom"],
            "fantasy": ["fantasy", "magic", "wizard", "dragon"],
        }
        for genre, keywords in genre_map.items():
            if any(kw in name for kw in keywords):
                clip.genre.append(genre)
        
        # Scene type detection
        if any(kw in name for kw in ["dialogue", "talk", "speech", "conversation", "say"]):
            clip.scene_type.append("dialogue")
        if any(kw in name for kw in ["action", "fight", "chase", "run"]):
            clip.scene_type.append("action")
        if any(kw in name for kw in ["reaction", "react", "response"]):
            clip.scene_type.append("reaction")
        if any(kw in name for kw in ["montage", "compilation", "mix"]):
            clip.scene_type.append("montage")
        
        # Default tags if nothing detected
        if not clip.mood:
            clip.mood = ["neutral"]
        if not clip.genre:
            clip.genre = ["unknown"]
        if not clip.scene_type:
            clip.scene_type = ["general"]
    
    def _apply_tags(self, clip: ClipInfo, tags: dict):
        """Apply manual tags to a clip."""
        for key, value in tags.items():
            if hasattr(clip, key):
                existing = getattr(clip, key)
                if isinstance(existing, list):
                    if isinstance(value, list):
                        existing.extend(value)
                    else:
                        existing.append(value)
                else:
                    setattr(clip, key, value)
    
    def search(self, query: Optional[str] = None, **filters) -> list[ClipInfo]:
        """Search clips by query and/or filters."""
        results = list(self.clips.values())
        
        if query:
            q = query.lower()
            results = [
                c for c in results
                if q in c.filename.lower()
                or q in c.title.lower()
                or q in c.source.lower()
                or any(q in kw for kw in c.dialogue_keywords)
                or any(q in m for m in c.mood)
                or any(q in g for g in c.genre)
            ]
        
        for key, value in filters.items():
            if isinstance(value, list):
                results = [c for c in results if any(v in getattr(c, key, []) for v in value)]
            else:
                results = [c for c in results if str(value).lower() in str(getattr(c, key, "")).lower()]
        
        return results
    
    def get_clips_for_short(self, 
                           min_duration: float = 5.0, 
                           max_duration: float = 60.0,
                           prefer_vertical: bool = True) -> list[ClipInfo]:
        """Get clips suitable for short-form content."""
        candidates = [
            c for c in self.clips.values()
            if min_duration <= c.duration <= max_duration
        ]
        
        if prefer_vertical:
            # Prefer vertical clips, then sort by duration (shorter first for quick cuts)
            candidates.sort(key=lambda c: (not c.is_vertical, c.duration))
        else:
            candidates.sort(key=lambda c: c.duration)
        
        return candidates
    
    def match_trend_to_clips(self, trend_tags: list[str], trend_name: str = "") -> list[ClipInfo]:
        """Match a trending audio's tags/mood to relevant clips."""
        all_clips = list(self.clips.values())
        scored = []
        
        for clip in all_clips:
            score = 0
            clip_all_tags = set(clip.mood + clip.genre + clip.scene_type + clip.content_flags)
            
            for tag in trend_tags:
                tag_lower = tag.lower()
                # Direct match
                if any(tag_lower == t.lower() for t in clip_all_tags):
                    score += 10
                # Partial match
                elif any(tag_lower in t.lower() or t.lower() in tag_lower for t in clip_all_tags):
                    score += 5
            
            # Bonus for dialogue scenes (good for subtitles)
            if "dialogue" in clip.scene_type:
                score += 3
            
            # Bonus for appropriate duration (15-45s is sweet spot)
            if 15 <= clip.duration <= 45:
                score += 5
            elif 10 <= clip.duration <= 60:
                score += 2
            
            if score > 0:
                scored.append((clip, score))
        
        scored.sort(key=lambda x: x[1], reverse=True)
        return [clip for clip, score in scored]
    
    def remove_clip(self, filepath: str):
        """Remove a clip from the database."""
        key = str(Path(filepath).resolve())
        if key in self.clips:
            del self.clips[key]
            self._save_db()
    
    def get_stats(self) -> dict:
        """Get database statistics."""
        clips = list(self.clips.values())
        return {
            "total_clips": len(clips),
            "total_duration": sum(c.duration for c in clips),
            "vertical_clips": sum(1 for c in clips if c.is_vertical),
            "horizontal_clips": sum(1 for c in clips if not c.is_vertical),
            "avg_duration": sum(c.duration for c in clips) / len(clips) if clips else 0,
            "genres": list(set(g for c in clips for g in c.genre)),
            "moods": list(set(m for c in clips for m in c.mood)),
        }
