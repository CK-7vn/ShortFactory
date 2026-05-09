"""Trend detection module — fetches trending audio/sounds from social platforms."""

import json
import logging
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field, asdict

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger("shortfactory.trends")


@dataclass
class TrendingAudio:
    """Represents a trending audio track."""
    name: str
    source: str                    # tiktok, youtube_shorts, instagram_reels
    url: Optional[str] = None
    audio_url: Optional[str] = None
    local_path: Optional[str] = None
    trend_score: int = 0           # 0-100 popularity
    uses_count: Optional[int] = None
    duration: Optional[float] = None
    tags: list[str] = field(default_factory=list)
    description: Optional[str] = None
    fetched_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self):
        return asdict(self)


class TrendCache:
    """Local JSON cache for trend data."""
    
    def __init__(self, cache_dir: str = "./trending_audio"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "trend_cache.json"
        self.data = self._load()
    
    def _load(self) -> dict:
        if self.cache_file.exists():
            with open(self.cache_file) as f:
                return json.load(f)
        return {"trends": [], "last_fetch": {}}
    
    def save(self):
        with open(self.cache_file, "w") as f:
            json.dump(self.data, f, indent=2)
    
    def is_fresh(self, source: str, cache_hours: int = 6) -> bool:
        last = self.data["last_fetch"].get(source)
        if not last:
            return False
        return datetime.fromisoformat(last) > datetime.now() - timedelta(hours=cache_hours)
    
    def update_fetch_time(self, source: str):
        self.data["last_fetch"][source] = datetime.now().isoformat()
        self.save()
    
    def add_trends(self, trends: list[TrendingAudio]):
        # Deduplicate by name+source
        existing_keys = {(t["name"], t["source"]) for t in self.data["trends"]}
        for trend in trends:
            d = trend.to_dict()
            key = (d["name"], d["source"])
            if key not in existing_keys:
                self.data["trends"].append(d)
                existing_keys.add(key)
        self.save()
    
    def get_trends(self, source: Optional[str] = None, min_score: int = 0) -> list[TrendingAudio]:
        results = []
        for t in self.data["trends"]:
            if source and t["source"] != source:
                continue
            if t["trend_score"] < min_score:
                continue
            results.append(TrendingAudio(**t))
        return sorted(results, key=lambda x: x.trend_score, reverse=True)


class TikTokTrendFetcher:
    """Fetch trending audio from TikTok via web scraping."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "en-US,en;q=0.9",
        })
    
    def fetch_trending_sounds(self, limit: int = 20) -> list[TrendingAudio]:
        """Fetch currently trending TikTok sounds."""
        trends = []
        
        # Method 1: TikTok discover/sounds page
        try:
            trends.extend(self._scrape_discover_sounds(limit))
        except Exception as e:
            logger.warning(f"TikTok discover scrape failed: {e}")
        
        # Method 2: Use public API endpoints for trending content
        if len(trends) < limit:
            try:
                trends.extend(self._fetch_api_trending(limit - len(trends)))
            except Exception as e:
                logger.warning(f"TikTok API fetch failed: {e}")
        
        # Method 3: Fallback to curated trending templates
        if not trends:
            logger.info("Using fallback trending audio templates")
            trends = self._fallback_trends()[:limit]
        
        return trends[:limit]
    
    def _scrape_discover_sounds(self, limit: int) -> list[TrendingAudio]:
        """Scrape TikTok's discover page for trending sounds."""
        sounds = []
        try:
            resp = self.session.get(
                "https://www.tiktok.com/discover",
                timeout=10
            )
            if resp.status_code == 200:
                # Extract trending hashtags and sound names from page
                soup = BeautifulSoup(resp.text, "html.parser")
                scripts = soup.find_all("script", {"id": "__UNIVERSAL_DATA_FOR_REHYDRATION__"})
                for script in scripts:
                    if script.string:
                        try:
                            data = json.loads(script.string)
                            # Navigate TikTok's data structure for sounds
                            props = data.get("__DEFAULT_SCOPE__", {}).get("webapp.discover", {})
                            # Try to extract sound data from various nested structures
                            for key, val in props.items():
                                if isinstance(val, dict):
                                    items = val.get("itemList", val.get("sounds", []))
                                    for item in items[:limit]:
                                        if isinstance(item, dict):
                                            sound = item.get("music", item.get("sound", item))
                                            if isinstance(sound, dict):
                                                sounds.append(TrendingAudio(
                                                    name=sound.get("title", sound.get("name", "Unknown")),
                                                    source="tiktok",
                                                    url=sound.get("playUrl", sound.get("url")),
                                                    trend_score=self._estimate_score(sound),
                                                    uses_count=sound.get("useCount", sound.get("stats", {}).get("useCount")),
                                                ))
                        except json.JSONDecodeError:
                            pass
        except requests.RequestException as e:
            logger.warning(f"TikTok discover request failed: {e}")
        
        return sounds[:limit]
    
    def _fetch_api_trending(self, limit: int) -> list[TrendingAudio]:
        """Fetch from TikTok's internal API endpoints."""
        sounds = []
        try:
            # TikTok's trending feed API
            resp = self.session.get(
                "https://www.tiktok.com/api/discover/topic/",
                params={"aid": "1988", "count": limit},
                timeout=10
            )
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("topic_list", data.get("ItemList", [])):
                    music = item.get("music", {})
                    if music:
                        sounds.append(TrendingAudio(
                            name=music.get("title", "Unknown"),
                            source="tiktok",
                            url=music.get("playUrl", ""),
                            trend_score=self._estimate_score(music),
                            uses_count=music.get("stats", {}).get("useCount") if isinstance(music.get("stats"), dict) else None,
                        ))
        except Exception as e:
            logger.debug(f"TikTok API trending failed: {e}")
        
        return sounds[:limit]
    
    def _estimate_score(self, data: dict) -> int:
        """Estimate a 0-100 trend score from available data."""
        uses = 0
        if isinstance(data.get("useCount"), int):
            uses = data["useCount"]
        elif isinstance(data.get("stats"), dict):
            uses = data["stats"].get("useCount", 0)
        
        if uses > 1_000_000:
            return 95
        elif uses > 500_000:
            return 85
        elif uses > 100_000:
            return 70
        elif uses > 50_000:
            return 55
        elif uses > 10_000:
            return 40
        else:
            return 25
    
    def _fallback_trends(self) -> list[TrendingAudio]:
        """Curated fallback of currently popular TikTok sound types."""
        return [
            TrendingAudio(name="Emotional Piano", source="tiktok", trend_score=90,
                         tags=["emotional", "dramatic", "sad"], description="Emotional piano background"),
            TrendingAudio(name="Upbeat Funk Bass", source="tiktok", trend_score=88,
                         tags=["upbeat", "fun", "energetic"], description="Funky bass-driven beat"),
            TrendingAudio(name="Suspense Build", source="tiktok", trend_score=85,
                         tags=["suspense", "thriller", "dramatic"], description="Building suspense music"),
            TrendingAudio(name="Lo-fi Chill Beat", source="tiktok", trend_score=82,
                         tags=["lofi", "chill", "relaxed"], description="Lo-fi hip hop beat"),
            TrendingAudio(name="Epic Orchestral Hit", source="tiktok", trend_score=80,
                         tags=["epic", "dramatic", "action"], description="Big orchestral moment"),
            TrendingAudio(name="Vocal Hook - Oh No", source="tiktok", trend_score=92,
                         tags=["vocal", "meme", "funny"], description="Oh no / oh oh oh vocal hook"),
            TrendingAudio(name="Synthwave Retro", source="tiktok", trend_score=78,
                         tags=["retro", "synthwave", "80s"], description="80s synthwave track"),
            TrendingAudio(name="Phone Ringing", source="tiktok", trend_score=75,
                         tags=["sfx", "alert", "dramatic"], description="Ringtone sound effect"),
            TrendingAudio(name="Plot Twist Sting", source="tiktok", trend_score=87,
                         tags=["twist", "dramatic", "reveal"], description="Plot twist reveal sound"),
            TrendingAudio(name="Heartbeat Accelerating", source="tiktok", trend_score=83,
                         tags=["tension", "suspense", "fear"], description="Speeding up heartbeat"),
        ]


class YouTubeShortsFetcher:
    """Fetch trending YouTube Shorts audio."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile",
        })
    
    def fetch_trending(self, limit: int = 20) -> list[TrendingAudio]:
        """Fetch trending YouTube Shorts sounds."""
        trends = []
        
        try:
            trends.extend(self._scrape_shorts(limit))
        except Exception as e:
            logger.warning(f"YouTube Shorts scrape failed: {e}")
        
        if not trends:
            trends = self._fallback_trends()[:limit]
        
        return trends[:limit]
    
    def _scrape_shorts(self, limit: int) -> list[TrendingAudio]:
        """Scrape YouTube Shorts trending page."""
        sounds = []
        try:
            resp = self.session.get(
                "https://www.youtube.com/shorts",
                timeout=10
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                # Extract ytInitialData for shorts
                scripts = soup.find_all("script")
                for script in scripts:
                    if script.string and "ytInitialData" in script.string:
                        match = re.search(r'var ytInitialData = ({.*?});', script.string)
                        if match:
                            data = json.loads(match.group(1))
                            # Navigate YouTube's data structure for shorts
                            contents = data.get("contents", {})
                            # Extract sound info from short videos
                            reels = (contents.get("twoColumnBrowseResultsRenderer", {})
                                    .get("tabs", [{}])[0]
                                    .get("tabRenderer", {})
                                    .get("content", {})
                                    .get("richGridRenderer", {})
                                    .get("contents", []))
                            for item in reels[:limit]:
                                video = (item.get("richItemRenderer", {})
                                        .get("content", {})
                                        .get("videoRenderer", {}))
                                if video:
                                    sound = video.get("shortBylineText", video.get("title", {}))
                                    name = sound.get("simpleText", "Unknown") if isinstance(sound, dict) else str(sound)
                                    sounds.append(TrendingAudio(
                                        name=name,
                                        source="youtube_shorts",
                                        url=f"https://youtube.com/shorts/{video.get('videoId', '')}",
                                        trend_score=70,
                                    ))
        except Exception as e:
            logger.debug(f"YouTube Shorts scrape error: {e}")
        
        return sounds
    
    def _fallback_trends(self) -> list[TrendingAudio]:
        return [
            TrendingAudio(name="Dramatic Violin", source="youtube_shorts", trend_score=88,
                         tags=["dramatic", "classical", "intense"]),
            TrendingAudio(name="Bass Drop", source="youtube_shorts", trend_score=85,
                         tags=["bass", "drop", "hype"]),
            TrendingAudio(name="Acoustic Guitar Chill", source="youtube_shorts", trend_score=80,
                         tags=["acoustic", "chill", "peaceful"]),
            TrendingAudio(name="Horror Ambience", source="youtube_shorts", trend_score=82,
                         tags=["horror", "scary", "dark"]),
            TrendingAudio(name="Nostalgic 8-bit", source="youtube_shorts", trend_score=78,
                         tags=["retro", "gaming", "8bit"]),
        ]


class InstagramReelsFetcher:
    """Fetch trending Instagram Reels audio (limited by authentication)."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 Mobile Safari/604.1",
        })
    
    def fetch_trending(self, limit: int = 20) -> list[TrendingAudio]:
        """Fetch trending Reels audio. Limited without auth."""
        # Instagram heavily guards their data, so we use a fallback approach
        return self._fallback_trends()[:limit]
    
    def _fallback_trends(self) -> list[TrendingAudio]:
        return [
            TrendingAudio(name="Aesthetic Piano", source="instagram_reels", trend_score=88,
                         tags=["aesthetic", "piano", "moody"]),
            TrendingAudio(name="Tropical House", source="instagram_reels", trend_score=84,
                         tags=["tropical", "summer", "upbeat"]),
            TrendingAudio(name="Dark Trap Beat", source="instagram_reels", trend_score=80,
                         tags=["trap", "dark", "hiphop"]),
            TrendingAudio(name="Indie Folk", source="instagram_reels", trend_score=76,
                         tags=["indie", "folk", "acoustic"]),
            TrendingAudio(name="EDM Build Up", source="instagram_reels", trend_score=82,
                         tags=["edm", "build", "energetic"]),
        ]


class TrendManager:
    """Main trend detection orchestrator."""
    
    def __init__(self, config: dict):
        self.config = config.get("trends", {})
        self.cache = TrendCache(self.config.get("audio_dir", "./trending_audio"))
        self.fetchers = {
            "tiktok": TikTokTrendFetcher(),
            "youtube_shorts": YouTubeShortsFetcher(),
            "instagram_reels": InstagramReelsFetcher(),
        }
    
    def fetch_all_trends(self, force: bool = False) -> list[TrendingAudio]:
        """Fetch trends from all configured sources."""
        all_trends = []
        cache_hours = self.config.get("cache_hours", 6)
        
        for source in self.config.get("sources", ["tiktok"]):
            if not force and self.cache.is_fresh(source, cache_hours):
                logger.info(f"Using cached trends for {source}")
                cached = self.cache.get_trends(source=source)
                all_trends.extend(cached)
                continue
            
            fetcher = self.fetchers.get(source)
            if not fetcher:
                logger.warning(f"Unknown trend source: {source}")
                continue
            
            try:
                trends = fetcher.fetch_trending_sounds() if hasattr(fetcher, 'fetch_trending_sounds') else fetcher.fetch_trending()
                all_trends.extend(trends)
                self.cache.add_trends(trends)
                self.cache.update_fetch_time(source)
                logger.info(f"Fetched {len(trends)} trends from {source}")
            except Exception as e:
                logger.error(f"Failed to fetch trends from {source}: {e}")
        
        min_score = self.config.get("min_trend_score", 0)
        return [t for t in all_trends if t.trend_score >= min_score]
    
    def get_cached_trends(self, source: Optional[str] = None) -> list[TrendingAudio]:
        """Get cached trends without fetching."""
        return self.cache.get_trends(source=source, min_score=self.config.get("min_trend_score", 0))
    
    def download_audio(self, trend: TrendingAudio) -> Optional[str]:
        """Download audio file for a trend."""
        if not trend.audio_url and not trend.url:
            logger.warning(f"No audio URL for trend: {trend.name}")
            return None
        
        audio_dir = Path(self.config.get("audio_dir", "./trending_audio"))
        audio_dir.mkdir(parents=True, exist_ok=True)
        
        safe_name = re.sub(r'[^\w\s-]', '', trend.name).replace(' ', '_')[:50]
        ext = "mp3"
        local_path = audio_dir / f"{safe_name}.{ext}"
        
        if local_path.exists():
            trend.local_path = str(local_path)
            return str(local_path)
        
        url = trend.audio_url or trend.url
        try:
            resp = requests.get(url, timeout=30, stream=True)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            trend.local_path = str(local_path)
            logger.info(f"Downloaded audio: {local_path}")
            return str(local_path)
        except Exception as e:
            logger.error(f"Failed to download audio for {trend.name}: {e}")
            return None
