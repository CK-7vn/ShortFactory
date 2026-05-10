"""Niche Manager — defines content niches, styles, and posting schedules."""

import json
import yaml
import logging
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime, time

logger = logging.getLogger("shortfactory.niche")


@dataclass
class NicheProfile:
    """Defines a content niche for automated short generation."""
    name: str
    display_name: str
    description: str
    
    # Content settings
    content_type: str = "movie"  # movie, gameplay, stock, mixed
    clip_sources: list[str] = field(default_factory=lambda: ["clipcafe"])
    search_queries: list[str] = field(default_factory=list)
    moods: list[str] = field(default_factory=list)
    
    # Style settings
    hook_style: str = "question"   # question, statement, reaction, list
    hook_templates: list[str] = field(default_factory=list)
    subtitle_style: str = "word_by_word"
    overlay_style: str = "viral"   # minimal, viral, cinematic
    audio_preference: str = "trending"  # trending, licensed, silent, original
    
    # Copyright settings
    max_clip_duration: int = 15
    require_commentary: bool = False
    commentary_style: str = "none"  # none, voiceover, text_reaction, ai_narration
    
    # Posting schedule
    posts_per_day: int = 3
    posting_times: list[str] = field(default_factory=lambda: ["09:00", "15:00", "20:00"])
    timezone: str = "America/New_York"
    
    # Tags and metadata
    hashtags: list[str] = field(default_factory=list)
    platform_tags: dict = field(default_factory=dict)  # platform-specific tags
    
    def to_dict(self):
        return asdict(self)


# Built-in niche templates
NICHE_TEMPLATES = {
    "movie_clips": NicheProfile(
        name="movie_clips",
        display_name="Movie Clips",
        description="Iconic movie moments with captions and trending audio",
        content_type="movie",
        clip_sources=["clipcafe"],
        search_queries=[
            "iconic scene", "famous movie quote", "best movie moment",
            "plot twist", "villain monologue", "hero speech",
        ],
        moods=["dramatic", "iconic", "suspense", "action", "funny"],
        hook_style="question",
        hook_templates=[
            "Name a more iconic scene... I'll wait 🎬",
            "POV: You just watched the greatest scene in cinema history",
            "This scene lived rent-free in everyone's head 🔥",
            "Nobody talks about how insane this scene was 😤",
            "Tell me this doesn't give you chills every time 👀",
            "The scene that broke the internet 💀",
            "Why nobody talks about this scene?? 😱",
            "This is peak cinema and I won't hear otherwise",
        ],
        subtitle_style="word_by_word",
        overlay_style="viral",
        audio_preference="trending",
        max_clip_duration=15,
        require_commentary=False,
        hashtags=["#movies", "#cinema", "#film", "#movieclips", "#fyp", "#viral"],
        posts_per_day=3,
    ),
    
    "movie_reactions": NicheProfile(
        name="movie_reactions",
        display_name="Movie Reactions",
        description="Movie clips with text reaction overlays",
        content_type="movie",
        clip_sources=["clipcafe"],
        search_queries=[
            "shocking scene", "plot twist", "unexpected ending",
            "creepy scene", "jump scare", "sad death scene",
        ],
        moods=["suspense", "scary", "dramatic", "sad"],
        hook_style="reaction",
        hook_templates=[
            "My jaw DROPPED 😱",
            "I was NOT ready for this 💀",
            "BRO WHAT?! 😭",
            "Nobody told me this was coming 😤",
            "I'm literally shaking right now",
            "This messed me up ngl 😭",
        ],
        subtitle_style="bold_highlight",
        overlay_style="viral",
        audio_preference="trending",
        max_clip_duration=20,
        require_commentary=False,
        commentary_style="text_reaction",
        hashtags=["#reaction", "#movieclips", "#shocking", "#fyp", "#viral"],
        posts_per_day=4,
    ),
    
    "motivational": NicheProfile(
        name="motivational",
        display_name="Motivational Clips",
        description="Inspirational movie speeches and quotes",
        content_type="movie",
        clip_sources=["clipcafe"],
        search_queries=[
            "motivational speech", "inspirational quote", "never give up",
            "rally speech", "coach speech", "underdog moment",
        ],
        moods=["motivational", "dramatic", "epic"],
        hook_style="statement",
        hook_templates=[
            "You needed to hear this today 💪",
            "Save this for when you need it 🔥",
            "This changed my perspective on everything",
            "The motivation you needed today 👇",
            "Listen to this every morning 🌅",
        ],
        subtitle_style="bold_highlight",
        overlay_style="cinematic",
        audio_preference="trending",
        max_clip_duration=25,
        require_commentary=False,
        hashtags=["#motivation", "#inspiration", "#mindset", "#motivational", "#fyp"],
        posts_per_day=2,
    ),
    
    "gameplay_funny": NicheProfile(
        name="gameplay_funny",
        display_name="Funny Gameplay",
        description="Hilarious gaming moments and fails",
        content_type="gameplay",
        clip_sources=["medal"],
        search_queries=[
            "funny fail", "epic fail", "rage", "game glitch",
            "clutch moment", "troll", "wtf moment",
        ],
        moods=["funny"],
        hook_style="reaction",
        hook_templates=[
            "I'm CRYING 😂😂😂",
            "This shouldn't be this funny 💀",
            "Bro couldn't be me 😭",
            "WHY IS THIS SO FUNNY 😂",
            "Nah this can't be real 💀💀💀",
        ],
        subtitle_style="word_by_word",
        overlay_style="viral",
        audio_preference="trending",
        max_clip_duration=20,
        require_commentary=False,
        hashtags=["#gaming", "#funny", "#gamingclips", "#fyp", "#viral", "#gamer"],
        posts_per_day=4,
    ),
    
    "horror": NicheProfile(
        name="horror",
        display_name="Horror Moments",
        description="Scary movie scenes and suspenseful moments",
        content_type="movie",
        clip_sources=["clipcafe"],
        search_queries=[
            "scary scene", "horror jump scare", "creepy scene",
            "terrifying moment", "horror movie ending",
        ],
        moods=["scary", "suspense", "tense"],
        hook_style="question",
        hook_templates=[
            "Scariest scene in movie history? 👀",
            "Don't watch this alone 😱",
            "I dare you to watch this with headphones 🎧",
            "This scene gave me nightmares 💀",
            "The tension in this scene is UNREAL 😰",
        ],
        subtitle_style="word_by_word",
        overlay_style="cinematic",
        audio_preference="trending",
        max_clip_duration=15,
        require_commentary=False,
        hashtags=["#horror", "#scary", "#horrortok", "#movieclips", "#fyp"],
        posts_per_day=3,
    ),
}


class NicheManager:
    """Manages niche profiles and content calendars."""
    
    def __init__(self, niches_dir: str = "./niches", configs_dir: str = "./configs"):
        self.niches_dir = Path(niches_dir)
        self.niches_dir.mkdir(parents=True, exist_ok=True)
        self.configs_dir = Path(configs_dir)
        self.configs_dir.mkdir(parents=True, exist_ok=True)
        self.profiles: dict[str, NicheProfile] = {}
        self._load_profiles()
    
    def _load_profiles(self):
        """Load saved niche profiles from both JSON and YAML files."""
        # Load from JSON files in niches/
        for path in self.niches_dir.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                name = data.get("name", path.stem)
                self.profiles[name] = NicheProfile(**data)
            except Exception as e:
                logger.warning(f"Failed to load niche {path}: {e}")
        
        # Load from YAML files in configs/
        for path in self.configs_dir.glob("*.yaml"):
            try:
                with open(path) as f:
                    data = yaml.safe_load(f)
                niche_data = data.get("niche", {})
                name = niche_data.get("name", path.stem)
                self.profiles[name] = NicheProfile(**niche_data)
            except Exception as e:
                logger.warning(f"Failed to load niche config {path}: {e}")
    
    def _save_profile(self, profile: NicheProfile):
        """Save a niche profile."""
        path = self.niches_dir / f"{profile.name}.json"
        with open(path, "w") as f:
            json.dump(profile.to_dict(), f, indent=2)
    
    def create_niche(self, name: str, template: Optional[str] = None, 
                     **overrides) -> NicheProfile:
        """Create a new niche profile from template or scratch."""
        if template and template in NICHE_TEMPLATES:
            profile = NicheProfile(**NICHE_TEMPLATES[template].to_dict())
            profile.name = name
        else:
            profile = NicheProfile(name=name, display_name=name.replace("_", " ").title())
        
        # Apply overrides
        for key, value in overrides.items():
            if hasattr(profile, key):
                setattr(profile, key, value)
        
        self.profiles[name] = profile
        self._save_profile(profile)
        logger.info(f"Created niche: {name}")
        return profile
    
    def get_niche(self, name: str) -> Optional[NicheProfile]:
        """Get a niche profile by name."""
        return self.profiles.get(name)
    
    def list_niches(self) -> list[NicheProfile]:
        """List all niche profiles."""
        return list(self.profiles.values())
    
    def get_search_queries(self, niche_name: str) -> list[str]:
        """Get search queries for a niche."""
        profile = self.profiles.get(niche_name)
        if not profile:
            return []
        return profile.search_queries
    
    def get_random_query(self, niche_name: str) -> str:
        """Get a random search query for a niche."""
        import random
        queries = self.get_search_queries(niche_name)
        return random.choice(queries) if queries else "trending"
    
    def get_hook(self, niche_name: str) -> str:
        """Get a random hook text for a niche."""
        import random
        profile = self.profiles.get(niche_name)
        if not profile or not profile.hook_templates:
            return "Watch this 👀"
        return random.choice(profile.hook_templates)
    
    def get_posting_schedule(self, niche_name: str) -> dict:
        """Get the posting schedule for a niche."""
        profile = self.profiles.get(niche_name)
        if not profile:
            return {}
        return {
            "posts_per_day": profile.posts_per_day,
            "posting_times": profile.posting_times,
            "timezone": profile.timezone,
        }
    
    def list_templates(self) -> dict[str, str]:
        """List available niche templates."""
        return {k: v.description for k, v in NICHE_TEMPLATES.items()}
    
    def remove_niche(self, name: str):
        """Remove a niche profile."""
        if name in self.profiles:
            del self.profiles[name]
            path = self.niches_dir / f"{name}.json"
            if path.exists():
                path.unlink()
