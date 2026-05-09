"""ShortFactory — Automated short-form trending video generator."""

__version__ = "1.0.0"
__author__ = "Pi (OpenClaw)"

from .orchestrator import Orchestrator
from .trends.fetcher import TrendManager, TrendingAudio
from .clips.manager import ClipManager, ClipInfo
from .subtitles.generator import SubtitleGenerator
from .assembly.engine import VideoAssembler, QuickAssembler
from .overlays.composer import OverlayComposer
