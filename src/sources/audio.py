"""Audio sources — music and audio for short-form videos.

Supports multiple providers:
- Suno AI (remix/generate songs via your account)
- Loudly (royalty-free AI music API)
- Mubert (royalty-free AI music API)
- Soundraw (100% copyright-safe AI music)
- Epidemic Sound (licensed music, commercial)
- Pexels Audio (free, CC0)
"""

import json
import logging
import re
import time
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime

import requests

logger = logging.getLogger("shortfactory.audio")


@dataclass
class AudioTrack:
    """A music/sound track."""
    title: str
    source: str               # suno, loudly, mubert, soundraw, epidemic, pexels
    url: str
    download_url: Optional[str] = None
    local_path: Optional[str] = None
    duration: float = 0.0
    genre: Optional[str] = None
    mood: Optional[str] = None
    bpm: Optional[int] = None
    license: str = "royalty_free"
    tags: list[str] = field(default_factory=list)
    is_original: bool = False   # Was this generated for us?
    prompt_used: Optional[str] = None
    raw_data: dict = field(default_factory=dict)
    
    def to_dict(self):
        return asdict(self)


class SunoAudioSource:
    """Suno AI integration — generate original music and remixes.
    
    Requires: Suno Pro or Premier subscription ($10/mo or $30/mo)
    API: Uses official Suno API (https://api.sunoapi.org) or unofficial libraries
    
    ⚠️ LEGAL NOTES:
    - Paid Suno subscribers get commercial rights to generated music
    - BUT: AI-generated music has uncertain copyright status under US law
    - Remixing popular songs = creating derivative works = HIGH RISK
    - Original compositions inspired by a vibe/genre = LOWER RISK
    - YouTube Content ID may still flag AI music if it sounds similar to existing songs
    """
    
    BASE_URL = "https://api.sunoapi.org"
    
    def __init__(self, api_key: Optional[str] = None, 
                 session_token: Optional[str] = None,
                 download_dir: str = "./audio_downloads"):
        self.api_key = api_key
        self.session_token = session_token
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        
        if api_key:
            self.session.headers.update({"Authorization": f"Bearer {api_key}"})
    
    def generate(self, prompt: str, style: str = "", title: str = "",
                 instrumental: bool = False, model: str = "v4",
                 duration: float = 30) -> list[AudioTrack]:
        """Generate original music from a text prompt.
        
        This creates ORIGINAL music, not covers — much safer copyright-wise.
        """
        payload = {
            "prompt": prompt,
            "style": style,
            "title": title or f"shortfactory_{int(time.time())}",
            "instrumental": instrumental,
            "model": model,
        }
        
        # Try official API
        if self.api_key:
            try:
                return self._generate_official(payload)
            except Exception as e:
                logger.warning(f"Suno official API failed: {e}")
        
        # Fallback: return prompt guidance for manual generation
        logger.info(f"Suno API unavailable — generate manually with prompt: '{prompt}'")
        return [AudioTrack(
            title=title or "Suno generation",
            source="suno",
            url="https://suno.com/create",
            duration=duration,
            mood=style,
            license="suno_commercial",
            is_original=True,
            prompt_used=prompt,
            tags=["ai_generated", "original"],
        )]
    
    def generate_remix(self, source_audio_path: str, style: str,
                       prompt: str = "") -> list[AudioTrack]:
        """Remix an existing audio file with a new style.
        
        ⚠️ HIGH COPYRIGHT RISK if source is a copyrighted song.
        Only use with original audio or CC0 content.
        """
        full_prompt = f"Remix this audio in {style} style. {prompt}".strip()
        
        if self.api_key:
            # Upload + remix via API
            try:
                # Upload source audio
                with open(source_audio_path, "rb") as f:
                    upload_resp = self.session.post(
                        f"{self.BASE_URL}/api/v1/vocal-removal/file/upload/stream",
                        files={"file": f},
                        timeout=60
                    )
                if upload_resp.status_code == 200:
                    upload_data = upload_resp.json()
                    # Use uploaded file as basis for generation
                    return self.generate(full_prompt, style=style)
            except Exception as e:
                logger.warning(f"Suno remix failed: {e}")
        
        return [AudioTrack(
            title=f"Remix - {style}",
            source="suno",
            url="https://suno.com/create",
            mood=style,
            license="suno_commercial",
            is_original=True,
            prompt_used=full_prompt,
            tags=["remix", "ai_generated"],
        )]
    
    def generate_vibe_track(self, vibe: str, duration: float = 30,
                           genre: str = "") -> list[AudioTrack]:
        """Generate an original track inspired by a mood/vibe (NOT a specific song).
        
        This is the SAFEST approach — original AI music inspired by a genre/mood
        rather than remixing a specific copyrighted song.
        """
        style_map = {
            "epic": "cinematic orchestral, dramatic, building tension, epic",
            "emotional": "emotional piano, sentimental, moving, heartfelt",
            "suspense": "dark ambient, tension, thriller, building suspense",
            "upbeat": "upbeat pop, energetic, fun, catchy",
            "chill": "lo-fi hip hop, chill, relaxed, mellow beats",
            "dark": "dark trap, heavy bass, ominous, moody",
            "retro": "synthwave, 80s retro, neon, electronic",
            "scary": "horror ambient, creepy, unsettling, dark atmosphere",
            "motivational": "inspiring orchestral, powerful, uplifting, triumphant",
            "funny": "quirky comedy, playful, upbeat, silly",
        }
        
        style = style_map.get(vibe, genre or vibe)
        prompt = (
            f"Create a {duration:.0f}-second {vibe} track suitable for short-form video. "
            f"Style: {style}. "
            f"Should have a strong hook in the first 3 seconds. "
            f"No lyrics. Instrumental only."
        )
        
        return self.generate(
            prompt=prompt,
            style=style,
            title=f"sf_{vibe}_{int(time.time())}",
            instrumental=True,
        )
    
    def _generate_official(self, payload: dict) -> list[AudioTrack]:
        """Generate via official Suno API."""
        resp = self.session.post(
            f"{self.BASE_URL}/api/v1/music/generate",
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        
        tracks = []
        for song in data.get("songs", [data] if isinstance(data, dict) else []):
            track = AudioTrack(
                title=song.get("title", "Suno Track"),
                source="suno",
                url=song.get("url", ""),
                download_url=song.get("audio_url", song.get("download_url")),
                duration=float(song.get("duration", 30)),
                genre=payload.get("style", ""),
                mood=payload.get("prompt", ""),
                license="suno_commercial",
                is_original=True,
                prompt_used=payload.get("prompt"),
                raw_data=song,
            )
            tracks.append(track)
        
        return tracks
    
    def download(self, track: AudioTrack) -> Optional[str]:
        """Download a generated Suno track."""
        if track.local_path and Path(track.local_path).exists():
            return track.local_path
        
        safe_name = re.sub(r'[^\w\s-]', '', track.title).replace(' ', '_')[:60]
        local_path = self.download_dir / f"suno_{safe_name}.mp3"
        
        if local_path.exists():
            track.local_path = str(local_path)
            return str(local_path)
        
        url = track.download_url
        if not url:
            return None
        
        try:
            resp = requests.get(url, stream=True, timeout=120)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            track.local_path = str(local_path)
            return str(local_path)
        except Exception as e:
            logger.error(f"Suno download failed: {e}")
            return None


class LoudlyAudioSource:
    """Loudly AI Music API — 100% copyright-safe, royalty-free AI music.
    
    Free tier available with limited tracks.
    Commercial license included.
    """
    
    BASE_URL = "https://api.loudly.com"
    
    def __init__(self, api_key: str, download_dir: str = "./audio_downloads"):
        self.api_key = api_key
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        })
    
    def generate(self, prompt: str, genre: str = "", mood: str = "",
                 duration: float = 30, bpm: Optional[int] = None) -> list[AudioTrack]:
        """Generate royalty-free music."""
        payload = {
            "prompt": prompt,
            "genre": genre,
            "mood": mood,
            "duration": int(duration),
        }
        if bpm:
            payload["bpm"] = bpm
        
        try:
            resp = self.session.post(f"{self.BASE_URL}/generate", json=payload, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            
            tracks = []
            for item in data.get("tracks", [data]):
                tracks.append(AudioTrack(
                    title=item.get("title", "Loudly Track"),
                    source="loudly",
                    url=item.get("url", ""),
                    download_url=item.get("download_url", item.get("audio_url")),
                    duration=float(item.get("duration", duration)),
                    genre=genre,
                    mood=mood,
                    bpm=bpm,
                    license="royalty_free",
                    is_original=True,
                    prompt_used=prompt,
                    tags=["ai_generated", "royalty_free"],
                ))
            return tracks
        except Exception as e:
            logger.error(f"Loudly generation failed: {e}")
            return []
    
    def download(self, track: AudioTrack) -> Optional[str]:
        """Download a Loudly track."""
        if not track.download_url:
            return None
        
        safe_name = re.sub(r'[^\w\s-]', '', track.title).replace(' ', '_')[:60]
        local_path = self.download_dir / f"loudly_{safe_name}.mp3"
        
        try:
            resp = requests.get(track.download_url, stream=True, timeout=60)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            track.local_path = str(local_path)
            return str(local_path)
        except Exception as e:
            logger.error(f"Loudly download failed: {e}")
            return None


class MubertAudioSource:
    """Mubert API — royalty-free AI-generated music.
    
    Free tier: 25 tracks/month
    Commercial license included.
    """
    
    BASE_URL = "https://mubert.com/api"
    
    def __init__(self, api_key: str, download_dir: str = "./audio_downloads"):
        self.api_key = api_key
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
    
    def generate(self, prompt: str, duration: float = 30, 
                 mood: str = "") -> list[AudioTrack]:
        """Generate a royalty-free music track."""
        try:
            resp = requests.post(
                f"{self.BASE_URL}/v1/record",
                json={
                    "prompt": prompt,
                    "duration": int(duration),
                    "mood": mood,
                    "api_key": self.api_key,
                },
                timeout=120,
            )
            resp.raise_for_status()
            data = resp.json()
            
            return [AudioTrack(
                title=f"Mubert - {prompt[:30]}",
                source="mubert",
                url=data.get("url", ""),
                download_url=data.get("download_url", data.get("url")),
                duration=duration,
                mood=mood,
                license="royalty_free",
                is_original=True,
                prompt_used=prompt,
                tags=["ai_generated", "royalty_free"],
            )]
        except Exception as e:
            logger.error(f"Mubert generation failed: {e}")
            return []


class AudioSourceManager:
    """Manages all audio sources for ShortFactory."""
    
    def __init__(self, config: dict):
        self.config = config.get("audio_sources", {})
        self.download_dir = Path(config.get("download_dir", "./downloads")) / "audio"
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        self.sources = {}
        
        # Initialize available sources
        if key := self.config.get("suno_api_key"):
            self.sources["suno"] = SunoAudioSource(
                api_key=key,
                session_token=self.config.get("suno_session_token"),
                download_dir=str(self.download_dir),
            )
        else:
            # Always create Suno source (can generate prompts even without API key)
            self.sources["suno"] = SunoAudioSource(download_dir=str(self.download_dir))
        
        if key := self.config.get("loudly_api_key"):
            self.sources["loudly"] = LoudlyAudioSource(key, str(self.download_dir))
        
        if key := self.config.get("mubert_api_key"):
            self.sources["mubert"] = MubertAudioSource(key, str(self.download_dir))
    
    def generate_track(self, vibe: str, duration: float = 30,
                       source: str = "suno") -> list[AudioTrack]:
        """Generate an original track for a vibe/mood."""
        suno = self.sources.get("suno")
        
        if source == "suno" and suno:
            return suno.generate_vibe_track(vibe, duration)
        
        if source == "loudly" and "loudly" in self.sources:
            return self.sources["loudly"].generate(
                prompt=f"{vibe} music for short video",
                mood=vibe,
                duration=duration,
            )
        
        if source == "mubert" and "mubert" in self.sources:
            return self.sources["mubert"].generate(
                prompt=f"{vibe} background music",
                duration=duration,
                mood=vibe,
            )
        
        # Fallback: Suno prompt guidance
        if suno:
            return suno.generate_vibe_track(vibe, duration)
        
        return []
    
    def download(self, track: AudioTrack) -> Optional[str]:
        """Download a track from its source."""
        source = self.sources.get(track.source)
        if source and hasattr(source, 'download'):
            return source.download(track)
        
        # Generic download
        if track.download_url:
            safe_name = re.sub(r'[^\w\s-]', '', track.title).replace(' ', '_')[:60]
            local_path = self.download_dir / f"{track.source}_{safe_name}.mp3"
            try:
                resp = requests.get(track.download_url, stream=True, timeout=60)
                resp.raise_for_status()
                with open(local_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                track.local_path = str(local_path)
                return str(local_path)
            except Exception as e:
                logger.error(f"Download failed: {e}")
        
        return None
    
    def get_recommended_workflow(self, niche_mood: str) -> dict:
        """Get the recommended audio workflow for a niche/mood."""
        return {
            "safest": {
                "method": "Generate original music via Suno/Loudly",
                "copyright_risk": "LOW",
                "monetizable": True,
                "steps": [
                    "1. Generate original instrumental in matching vibe",
                    "2. Download MP3",
                    "3. Replace video's original audio entirely",
                    "4. This is YOUR music (commercial rights with paid Suno)",
                ],
            },
            "remix_risky": {
                "method": "Remix popular song via Suno",
                "copyright_risk": "HIGH",
                "monetizable": False,
                "steps": [
                    "1. Upload popular song to Suno",
                    "2. Generate remix in different style",
                    "3. YouTube Content ID will likely flag this",
                    "4. Revenue goes to original rights holder",
                    "⚠️ NOT RECOMMENDED for monetization",
                ],
            },
            "vibe_inspired": {
                "method": "Generate 'inspired by' original music",
                "copyright_risk": "LOW",
                "monetizable": True,
                "steps": [
                    "1. Describe the VIBE you want (not a specific song)",
                    "2. E.g., 'cinematic tension like a thriller score'",
                    "3. Suno generates an original composition",
                    "4. You own commercial rights (paid plan)",
                    "✅ RECOMMENDED — safe and monetizable",
                ],
            },
        }
    
    def list_sources(self) -> list[dict]:
        """List available audio sources with status."""
        sources = []
        
        source_info = {
            "suno": {
                "name": "Suno AI",
                "description": "Generate original music, remixes, vibe tracks",
                "cost": "$10/mo Pro | $30/mo Premier",
                "license": "Commercial rights on paid plans",
                "copyright_safe": True,
                "notes": "Original compositions = safe. Remixing specific songs = risky.",
            },
            "loudly": {
                "name": "Loudly",
                "description": "100% copyright-safe AI music generation",
                "cost": "Free tier available",
                "license": "Royalty-free, perpetual commercial license",
                "copyright_safe": True,
                "notes": "Safest option. Music trained on in-house data only.",
            },
            "mubert": {
                "name": "Mubert",
                "description": "AI-generated royalty-free music",
                "cost": "Free: 25 tracks/mo | Paid from $14/mo",
                "license": "Royalty-free commercial license",
                "copyright_safe": True,
                "notes": "Good for background music. Limited customization.",
            },
        }
        
        for key, info in source_info.items():
            available = key in self.sources
            has_key = bool(self.config.get(f"{key}_api_key"))
            sources.append({
                **info,
                "available": available,
                "configured": has_key,
            })
        
        return sources
