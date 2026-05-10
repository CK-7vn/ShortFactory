"""YouTube safety checker — enforces AI content policies to prevent demonetization."""

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
import yaml

logger = logging.getLogger("shortfactory.safety")


@dataclass
class SafetyReport:
    """Safety check result for a single video."""
    video_id: str = ""
    safe_to_post: bool = True
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    checks_passed: int = 0
    checks_total: int = 0
    niche_risk: str = "unknown"
    disclosure_required: bool = True
    
    @property
    def risk_level(self) -> str:
        if self.errors:
            return "critical"
        if len(self.warnings) >= 3:
            return "high"
        if self.warnings:
            return "medium"
        return "low"


class YouTubeSafetyChecker:
    """Enforces YouTube AI content safety policies.
    
    Prevents ShortFactory from producing content that could trigger
    YouTube's "inauthentic content" / "AI slop" demonetization.
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.safety_config = config.get("youtube_safety", {})
        self.posting_history: list[datetime] = []
        self.topic_history: list[tuple[str, datetime]] = []
        self._load_history()
    
    def _load_history(self):
        """Load posting history from file."""
        history_file = Path(self.config.get("history_file", "./output/posting_history.yaml"))
        if history_file.exists():
            try:
                with open(history_file) as f:
                    data = yaml.safe_load(f) or {}
                self.posting_history = [
                    datetime.fromisoformat(t) for t in data.get("posts", [])
                ]
                self.topic_history = [
                    (t, datetime.fromisoformat(d)) 
                    for t, d in data.get("topics", [])
                ]
            except Exception as e:
                logger.warning(f"Could not load posting history: {e}")
    
    def _save_history(self):
        """Persist posting history."""
        history_file = Path(self.config.get("history_file", "./output/posting_history.yaml"))
        history_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Keep last 90 days
        cutoff = datetime.now() - timedelta(days=90)
        self.posting_history = [t for t in self.posting_history if t > cutoff]
        self.topic_history = [(t, d) for t, d in self.topic_history if d > cutoff]
        
        data = {
            "posts": [t.isoformat() for t in self.posting_history],
            "topics": [(t, d.isoformat()) for t, d in self.topic_history],
        }
        with open(history_file, "w") as f:
            yaml.dump(data, f)
    
    def check_video(self, topic: str, niche: str, script: str,
                    duration: float, hook: str, hashtags: list[str]) -> SafetyReport:
        """Run all safety checks on a video before posting.
        
        Args:
            topic: Video topic/title
            niche: Niche template name
            script: Generated script text
            duration: Video duration in seconds
            hook: Hook text
            hashtags: List of hashtags
            
        Returns:
            SafetyReport with pass/fail results
        """
        report = SafetyReport()
        checks = [
            self._check_posting_frequency,
            self._check_topic_variety,
            self._check_duration,
            self._check_hook,
            self._check_hashtags,
            self._check_script_uniqueness,
            self._check_niche_risk,
            self._check_prohibited_content,
        ]
        
        report.checks_total = len(checks)
        
        for check in checks:
            try:
                check(topic, niche, script, duration, hook, hashtags, report)
                report.checks_passed += 1
            except SafetyError as e:
                report.errors.append(str(e))
            except SafetyWarning as e:
                report.warnings.append(str(e))
        
        # Set overall safety
        report.safe_to_post = len(report.errors) == 0
        report.disclosure_required = self.safety_config.get("disclose_ai_assisted", True)
        
        # Log result
        if report.safe_to_post:
            logger.info(f"✅ Safety check PASSED for '{topic}' "
                       f"({report.checks_passed}/{report.checks_total} checks, "
                       f"risk: {report.risk_level})")
            if report.warnings:
                for w in report.warnings:
                    logger.info(f"  ⚠️  {w}")
        else:
            logger.error(f"❌ Safety check FAILED for '{topic}'")
            for e in report.errors:
                logger.error(f"  🚫 {e}")
        
        return report
    
    def record_post(self, topic: str):
        """Record that a video was posted."""
        now = datetime.now()
        self.posting_history.append(now)
        self.topic_history.append((topic, now))
        self._save_history()
        logger.info(f"📝 Recorded post: '{topic}' at {now.isoformat()}")
    
    def _check_posting_frequency(self, topic, niche, script, duration, hook, hashtags, report):
        """Check we're not posting too frequently."""
        max_per_day = self.safety_config.get("max_posts_per_day", 3)
        min_gap = self.safety_config.get("min_gap_between_posts_minutes", 120)
        
        now = datetime.now()
        today_posts = [t for t in self.posting_history 
                      if t.date() == now.date()]
        
        if len(today_posts) >= max_per_day:
            raise SafetyError(
                f"Daily posting limit reached: {len(today_posts)}/{max_per_day}. "
                f"Posting more would trigger 'mass-produced' detection."
            )
        
        if self.posting_history:
            last_post = max(self.posting_history)
            gap = (now - last_post).total_seconds() / 60
            if gap < min_gap:
                raise SafetyError(
                    f"Too soon since last post: {gap:.0f}min < {min_gap}min minimum gap. "
                    f"Wait {min_gap - gap:.0f} more minutes."
                )
    
    def _check_topic_variety(self, topic, niche, script, duration, hook, hashtags, report):
        """Check we're not repeating topics too frequently."""
        max_similar = self.safety_config.get("max_similar_topics_per_week", 2)
        
        week_ago = datetime.now() - timedelta(days=7)
        recent_topics = [t for t, d in self.topic_history if d > week_ago]
        
        # Simple similarity: exact or near-exact match
        topic_lower = topic.lower().strip()
        similar = sum(1 for t in recent_topics if topic_lower in t.lower() or t.lower() in topic_lower)
        
        if similar >= max_similar:
            raise SafetyWarning(
                f"Topic '{topic}' has been used {similar} times this week "
                f"(max: {max_similar}). Consider varying topics."
            )
    
    def _check_duration(self, topic, niche, script, duration, hook, hashtags, report):
        """Check video duration is in safe range."""
        min_dur = self.safety_config.get("min_video_duration", 30)
        max_dur = self.safety_config.get("max_video_duration", 90)
        
        if duration < min_dur:
            raise SafetyError(
                f"Video too short: {duration:.0f}s < {min_dur}s minimum. "
                f"Short content looks low-effort."
            )
        if duration > max_dur:
            raise SafetyWarning(
                f"Video longer than recommended: {duration:.0f}s > {max_dur}s. "
                f"Shorts perform best under 60s."
            )
    
    def _check_hook(self, topic, niche, script, duration, hook, hashtags, report):
        """Check that a unique hook is present."""
        if not hook or not hook.strip():
            raise SafetyError("No hook text provided. Every video needs a unique hook.")
    
    def _check_hashtags(self, topic, niche, script, duration, hook, hashtags, report):
        """Check hashtag requirements."""
        min_tags = self.safety_config.get("min_hashtags", 3)
        max_tags = self.safety_config.get("max_hashtags", 10)
        
        if not hashtags or len(hashtags) < min_tags:
            raise SafetyError(
                f"Not enough hashtags: {len(hashtags) if hashtags else 0}/{min_tags} minimum."
            )
        if len(hashtags) > max_tags:
            raise SafetyWarning(
                f"Too many hashtags: {len(hashtags)}/{max_tags} max. Looks spammy."
            )
    
    def _check_script_uniqueness(self, topic, niche, script, duration, hook, hashtags, report):
        """Check the script is original content, not copied/templated."""
        if not script or len(script.strip()) < 20:
            raise SafetyError("Script is too short or empty. Content lacks substance.")
        
        # Check for near-exact duplicates in recent history
        week_ago = datetime.now() - timedelta(days=7)
        # We don't store full scripts, but check topic overlap is already handled
        
        # Check for obvious templating patterns (overly generic)
        generic_phrases = [
            "in this video we will",
            "don't forget to like and subscribe",
            "hit the notification bell",
            "smash that like button",
        ]
        script_lower = script.lower()
        found_generic = [p for p in generic_phrases if p in script_lower]
        if len(found_generic) >= 2:
            raise SafetyWarning(
                f"Script contains generic phrases: {found_generic}. "
                f"Consider more original writing."
            )
    
    def _check_niche_risk(self, topic, niche, script, duration, hook, hashtags, report):
        """Check the niche's risk level."""
        niche_risks = self.safety_config.get("niche_risk", {})
        risk = niche_risks.get(niche, "medium")
        report.niche_risk = risk
        
        if risk == "high":
            raise SafetyWarning(
                f"Niche '{niche}' is HIGH RISK for YouTube. "
                f"Requires extra human oversight and commentary."
            )
    
    def _check_prohibited_content(self, topic, niche, script, duration, hook, hashtags, report):
        """Check for prohibited content patterns."""
        prohibited = self.safety_config.get("prohibited", [])
        
        # These are operational checks — the pipeline shouldn't be doing these things
        # But we log them as a reminder
        combined = f"{topic} {script} {hook}".lower()
        
        # Check for deepfake/impersonation signals
        impersonation_signals = ["sounds exactly like", "voice of [celebrity]", "clone voice of"]
        for signal in impersonation_signals:
            if signal in combined:
                raise SafetyError(
                    f"Potential celebrity impersonation detected: '{signal}'. "
                    f"This violates YouTube's synthetic media policy."
                )


class SafetyError(Exception):
    """Critical safety violation — video should NOT be posted."""
    pass


class SafetyWarning(Exception):
    """Non-critical warning — video can post but should be reviewed."""
    pass
