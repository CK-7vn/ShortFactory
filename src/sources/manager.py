"""Clip source integrations — find and download clips from various platforms."""

import json
import logging
import re
import time
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime

import requests

logger = logging.getLogger("shortfactory.sources")


@dataclass
class ClipResult:
    """A clip found from a source."""
    title: str
    source: str              # clipcafe, medal, pexels, youtube, pixabay
    url: str
    download_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration: float = 0.0
    width: int = 0
    height: int = 0
    local_path: Optional[str] = None
    description: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    movie_title: Optional[str] = None
    characters: list[str] = field(default_factory=list)
    transcript: Optional[str] = None
    content_type: str = "movie"  # movie, gameplay, stock, user
    license: str = "copyright"  # copyright, cc_by, cc0, royalty_free
    slug: Optional[str] = None
    raw_data: dict = field(default_factory=dict)
    
    def to_dict(self):
        return asdict(self)


class ClipCafeSource:
    """Clip.cafe API — movie and TV show clips database (5M+ quotes from 20K+ movies)."""
    
    BASE_URL = "https://api.clip.cafe"
    
    def __init__(self, api_key: str, download_dir: str = "./downloads"):
        self.api_key = api_key
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
    
    def search(self, query: str, limit: int = 10, **filters) -> list[ClipResult]:
        """Search for movie clips by query and filters."""
        params = {
            "api_key": self.api_key,
            "title": query,
        }
        # Add optional filters
        for key in ["actors", "characters", "movie_title", "movie_year", "transcript"]:
            if key in filters:
                params[key] = filters[key]
        
        try:
            resp = self.session.get(f"{self.BASE_URL}/", params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.error(f"Clip.cafe search failed: {e}")
            return []
        
        clips = []
        items = data if isinstance(data, list) else data.get("clips", data.get("results", []))
        
        for item in items[:limit]:
            if isinstance(item, dict):
                clip = ClipResult(
                    title=item.get("title", item.get("quote", "")),
                    source="clipcafe",
                    url=item.get("url", item.get("clip_url", "")),
                    download_url=item.get("video_url", item.get("download_url")),
                    thumbnail_url=item.get("thumbnail", item.get("image")),
                    duration=float(item.get("duration", 0)),
                    description=item.get("description", ""),
                    tags=self._extract_tags(item),
                    movie_title=item.get("movie_title", item.get("movie", "")),
                    characters=item.get("characters", []),
                    transcript=item.get("transcript", item.get("quote", "")),
                    content_type="movie",
                    license="copyright",
                    slug=item.get("slug", ""),
                    raw_data=item,
                )
                # Store the download key if provided
                if item.get("key"):
                    clip.raw_data["download_key"] = item["key"]
                clips.append(clip)
        
        logger.info(f"Clip.cafe: Found {len(clips)} clips for '{query}'")
        return clips
    
    def search_by_mood(self, mood: str, limit: int = 10) -> list[ClipResult]:
        """Search for clips by emotional mood."""
        mood_queries = {
            "dramatic": ["dramatic scene", "intense moment", "confrontation"],
            "funny": ["funny scene", "comedy moment", "hilarious"],
            "scary": ["horror scene", "scary moment", "jump scare"],
            "romantic": ["romantic scene", "love scene", "kiss"],
            "sad": ["sad scene", "emotional moment", "crying"],
            "action": ["action scene", "fight scene", "chase"],
            "suspense": ["suspense scene", "thriller moment", "tension"],
            "iconic": ["iconic scene", "famous quote", "legendary"],
            "motivational": ["motivational speech", "inspirational", "never give up"],
            "villain": ["villain monologue", "villain speech", "evil plan"],
        }
        
        queries = mood_queries.get(mood, [mood])
        all_clips = []
        for q in queries:
            all_clips.extend(self.search(q, limit=limit // len(queries) + 1))
        
        return all_clips[:limit]
    
    def search_by_quote(self, quote: str, limit: int = 5) -> list[ClipResult]:
        """Search for a specific movie quote."""
        return self.search(quote, limit=limit, transcript=quote)
    
    def download(self, clip: ClipResult) -> Optional[str]:
        """Download a clip from Clip.cafe."""
        if clip.local_path and Path(clip.local_path).exists():
            return clip.local_path
        
        safe_name = re.sub(r'[^\w\s-]', '', clip.title).replace(' ', '_')[:60]
        local_path = self.download_dir / f"{safe_name}.mp4"
        
        if local_path.exists():
            clip.local_path = str(local_path)
            return str(local_path)
        
        # Try direct download URL first
        download_url = clip.download_url
        
        # If we have a slug and key, construct the download URL
        if not download_url and clip.slug and clip.raw_data.get("download_key"):
            params = {
                "api_key": self.api_key,
                "slug": clip.slug,
                "key": clip.raw_data["download_key"],
            }
            try:
                resp = self.session.get(f"{self.BASE_URL}/download", params=params, 
                                       stream=True, timeout=60)
                resp.raise_for_status()
                with open(local_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                clip.local_path = str(local_path)
                logger.info(f"Downloaded: {local_path.name}")
                return str(local_path)
            except Exception as e:
                logger.error(f"Clip.cafe download failed: {e}")
        
        # Fallback: try direct URL
        if download_url:
            try:
                resp = self.session.get(download_url, stream=True, timeout=60)
                resp.raise_for_status()
                with open(local_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                clip.local_path = str(local_path)
                logger.info(f"Downloaded: {local_path.name}")
                return str(local_path)
            except Exception as e:
                logger.error(f"Direct download failed: {e}")
        
        return None
    
    def _extract_tags(self, item: dict) -> list[str]:
        tags = []
        for key in ["tags", "genres", "moods"]:
            val = item.get(key, [])
            if isinstance(val, list):
                tags.extend(str(v) for v in val)
            elif isinstance(val, str):
                tags.append(val)
        return tags


class MedalSource:
    """Medal.tv API — gameplay clips from real gamers."""
    
    BASE_URL = "https://medal.tv/api"
    
    def __init__(self, download_dir: str = "./downloads"):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "ShortFactory/2.0"
        })
    
    def search(self, query: str, limit: int = 10, game: Optional[str] = None) -> list[ClipResult]:
        """Search for gameplay clips."""
        params = {
            "q": query,
            "limit": limit,
        }
        if game:
            params["game"] = game
        
        try:
            resp = self.session.get(f"{self.BASE_URL}/clips/search", params=params, timeout=15)
            if resp.status_code != 200:
                # Try alternative endpoint
                resp = self.session.get(
                    "https://medal.tv/clips",
                    params={"q": query},
                    timeout=15
                )
                return self._parse_html_results(resp.text, limit)
            
            data = resp.json()
        except Exception as e:
            logger.error(f"Medal.tv search failed: {e}")
            return self._fallback_gameplay(query, limit)
        
        clips = []
        items = data if isinstance(data, list) else data.get("clips", data.get("results", []))
        
        for item in items[:limit]:
            if isinstance(item, dict):
                clip = ClipResult(
                    title=item.get("title", f"Gameplay clip - {query}"),
                    source="medal",
                    url=item.get("url", item.get("link", "")),
                    download_url=item.get("videoUrl", item.get("mp4", item.get("url"))),
                    thumbnail_url=item.get("thumbnail", item.get("thumb")),
                    duration=float(item.get("lengthSeconds", item.get("duration", 0))),
                    width=int(item.get("width", 0)),
                    height=int(item.get("height", 0)),
                    description=item.get("description", ""),
                    tags=item.get("tags", [query]),
                    content_type="gameplay",
                    license="user_generated",
                    raw_data=item,
                )
                clips.append(clip)
        
        logger.info(f"Medal.tv: Found {len(clips)} clips for '{query}'")
        return clips if clips else self._fallback_gameplay(query, limit)
    
    def get_trending(self, limit: int = 10) -> list[ClipResult]:
        """Get trending gameplay clips."""
        try:
            resp = self.session.get(f"{self.BASE_URL}/clips/trending", 
                                   params={"limit": limit}, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                items = data if isinstance(data, list) else data.get("clips", [])
                # Parse similar to search
                clips = []
                for item in items[:limit]:
                    if isinstance(item, dict):
                        clips.append(ClipResult(
                            title=item.get("title", "Trending gameplay"),
                            source="medal",
                            url=item.get("url", ""),
                            download_url=item.get("videoUrl", item.get("mp4")),
                            thumbnail_url=item.get("thumbnail"),
                            duration=float(item.get("lengthSeconds", 0)),
                            content_type="gameplay",
                            license="user_generated",
                            tags=["trending", "gameplay"],
                            raw_data=item,
                        ))
                return clips
        except Exception as e:
            logger.debug(f"Medal.tv trending failed: {e}")
        
        return self._fallback_gameplay("trending", limit)
    
    def download(self, clip: ClipResult) -> Optional[str]:
        """Download a gameplay clip."""
        if clip.local_path and Path(clip.local_path).exists():
            return clip.local_path
        
        safe_name = re.sub(r'[^\w\s-]', '', clip.title).replace(' ', '_')[:60]
        local_path = self.download_dir / f"gameplay_{safe_name}.mp4"
        
        if local_path.exists():
            clip.local_path = str(local_path)
            return str(local_path)
        
        url = clip.download_url or clip.url
        if not url:
            return None
        
        try:
            resp = self.session.get(url, stream=True, timeout=60,
                                   headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            clip.local_path = str(local_path)
            logger.info(f"Downloaded: {local_path.name}")
            return str(local_path)
        except Exception as e:
            logger.error(f"Medal.tv download failed: {e}")
            return None
    
    def _parse_html_results(self, html: str, limit: int) -> list[ClipResult]:
        """Fallback: parse HTML results."""
        # Medal.tv is JS-rendered, so this likely won't find much
        return self._fallback_gameplay("gameplay", limit)
    
    def _fallback_gameplay(self, query: str, limit: int) -> list[ClipResult]:
        """Return search guidance when API is unavailable."""
        logger.info(f"Medal.tv API unavailable — returning search guidance for '{query}'")
        return [
            ClipResult(
                title=f"Search Medal.tv: {query}",
                source="medal",
                url=f"https://medal.tv/clips?q={query.replace(' ', '+')}",
                content_type="gameplay",
                license="user_generated",
                tags=[query, "gameplay"],
            )
        ]


class PexelsSource:
    """Pexels API — free stock video (CC0-like license)."""
    
    BASE_URL = "https://api.pexels.com/videos"
    
    def __init__(self, api_key: str, download_dir: str = "./downloads"):
        self.api_key = api_key
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"Authorization": api_key})
    
    def search(self, query: str, limit: int = 10, orientation: str = "portrait") -> list[ClipResult]:
        """Search for stock videos."""
        params = {
            "query": query,
            "per_page": limit,
            "orientation": orientation,
        }
        
        try:
            resp = self.session.get(f"{self.BASE_URL}/search", params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.error(f"Pexels search failed: {e}")
            return []
        
        clips = []
        for video in data.get("videos", [])[:limit]:
            # Pick the best quality file
            files = video.get("video_files", [])
            best = max(files, key=lambda f: f.get("width", 0)) if files else {}
            
            clip = ClipResult(
                title=f"Pexels: {query} ({video.get('id', '')})",
                source="pexels",
                url=video.get("url", ""),
                download_url=best.get("link"),
                thumbnail_url=video.get("image"),
                duration=float(video.get("duration", 0)),
                width=int(best.get("width", 0)),
                height=int(best.get("height", 0)),
                description=f"Stock video: {query}",
                tags=[query, "stock", "free"],
                content_type="stock",
                license="cc0",  # Pexels license (essentially CC0)
                raw_data=video,
            )
            clips.append(clip)
        
        logger.info(f"Pexels: Found {len(clips)} videos for '{query}'")
        return clips
    
    def download(self, clip: ClipResult) -> Optional[str]:
        """Download a Pexels video."""
        if clip.local_path and Path(clip.local_path).exists():
            return clip.local_path
        
        safe_name = f"pexels_{clip.raw_data.get('id', 'unknown')}"
        local_path = self.download_dir / f"{safe_name}.mp4"
        
        if local_path.exists():
            clip.local_path = str(local_path)
            return str(local_path)
        
        if not clip.download_url:
            return None
        
        try:
            resp = requests.get(clip.download_url, stream=True, timeout=120)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            clip.local_path = str(local_path)
            logger.info(f"Downloaded: {local_path.name}")
            return str(local_path)
        except Exception as e:
            logger.error(f"Pexels download failed: {e}")
            return None


class SourceManager:
    """Manages all clip sources — unified search and download."""
    
    def __init__(self, config: dict):
        self.config = config.get("sources", {})
        self.download_dir = Path(config.get("download_dir", "./downloads"))
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        self.sources = {}
        
        # Initialize available sources
        if api_key := self.config.get("clipcafe_api_key"):
            self.sources["clipcafe"] = ClipCafeSource(api_key, str(self.download_dir))
        
        if api_key := self.config.get("pexels_api_key"):
            self.sources["pexels"] = PexelsSource(api_key, str(self.download_dir))
        
        # Medal.tv doesn't require an API key
        self.sources["medal"] = MedalSource(str(self.download_dir))
        
        # Track downloads
        self._download_log = self.download_dir / "download_log.json"
    
    def search(self, query: str, sources: Optional[list[str]] = None,
               limit: int = 10, **kwargs) -> list[ClipResult]:
        """Search across all available sources."""
        sources = sources or list(self.sources.keys())
        all_results = []
        
        for source_name in sources:
            source = self.sources.get(source_name)
            if not source:
                logger.warning(f"Source not available: {source_name}")
                continue
            
            try:
                if isinstance(source, ClipCafeSource):
                    results = source.search(query, limit=limit, **kwargs)
                elif isinstance(source, MedalSource):
                    results = source.search(query, limit=limit, **kwargs)
                elif isinstance(source, PexelsSource):
                    results = source.search(query, limit=limit, **kwargs)
                else:
                    results = source.search(query, limit=limit, **kwargs)
                
                all_results.extend(results)
            except Exception as e:
                logger.error(f"Search failed on {source_name}: {e}")
        
        return all_results[:limit * 2]  # Allow extra for dedup
    
    def search_by_mood(self, mood: str, limit: int = 10) -> list[ClipResult]:
        """Search for clips matching an emotional mood."""
        results = []
        
        if "clipcafe" in self.sources:
            results.extend(self.sources["clipcafe"].search_by_mood(mood, limit))
        
        if not results:
            # Fallback: generic search
            results = self.search(f"{mood} moment", limit=limit)
        
        return results[:limit]
    
    def download(self, clip: ClipResult) -> Optional[str]:
        """Download a clip from its source."""
        source = self.sources.get(clip.source)
        if source and hasattr(source, 'download'):
            path = source.download(clip)
            if path:
                self._log_download(clip, path)
            return path
        
        # Generic download
        if clip.download_url:
            safe_name = re.sub(r'[^\w\s-]', '', clip.title).replace(' ', '_')[:60]
            local_path = self.download_dir / f"{clip.source}_{safe_name}.mp4"
            try:
                resp = requests.get(clip.download_url, stream=True, timeout=120)
                resp.raise_for_status()
                with open(local_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                clip.local_path = str(local_path)
                self._log_download(clip, str(local_path))
                return str(local_path)
            except Exception as e:
                logger.error(f"Download failed: {e}")
        
        return None
    
    def download_batch(self, clips: list[ClipResult]) -> list[str]:
        """Download multiple clips."""
        paths = []
        for clip in clips:
            path = self.download(clip)
            if path:
                paths.append(path)
            time.sleep(1)  # Rate limiting
        return paths
    
    def _log_download(self, clip: ClipResult, path: str):
        """Log a download."""
        log = {}
        if self._download_log.exists():
            with open(self._download_log) as f:
                log = json.load(f)
        
        log[path] = {
            "title": clip.title,
            "source": clip.source,
            "url": clip.url,
            "downloaded": datetime.now().isoformat(),
            "license": clip.license,
        }
        
        with open(self._download_log, "w") as f:
            json.dump(log, f, indent=2)
    
    def get_available_sources(self) -> list[str]:
        """List available (configured) sources."""
        return list(self.sources.keys())
