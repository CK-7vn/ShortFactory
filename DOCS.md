# ShortFactory — Complete Guide

## Table of Contents
1. [Overview](#overview)
2. [Installation](#installation)
3. [Quick Start](#quick-start)
4. [Architecture](#architecture)
5. [Module Reference](#module-reference)
6. [Configuration Guide](#configuration-guide)
7. [API Usage](#api-usage)
8. [Advanced Workflows](#advanced-workflows)
9. [Troubleshooting](#troubleshooting)

---

## Overview

ShortFactory is an automated pipeline that converts movie/video clips into viral short-form content (TikTok, YouTube Shorts, Instagram Reels). It handles the entire process:

```
Movie Clips → Trend Detection → Clip Matching → Subtitles → Assembly → Ready-to-Upload Shorts
```

### Key Features

- **Trend Detection**: Scrapes trending audio from TikTok, YouTube Shorts, Instagram Reels
- **Smart Matching**: AI matches trending audio to clips based on mood, genre, and tags
- **Auto Subtitles**: Whisper transcription with animated word-by-word captions
- **Video Assembly**: FFmpeg-powered cropping (16:9 → 9:16), overlay, audio mixing
- **Dynamic Overlays**: Hook text, progress bars, watermark, emoji reactions
- **Batch Processing**: Generate dozens of shorts unattended

---

## Installation

### Prerequisites

```bash
# FFmpeg (with ASS subtitle support)
sudo apt install ffmpeg

# Python dependencies
pip install -r requirements.txt

# Optional: faster-whisper (recommended over openai-whisper)
pip install faster-whisper
```

### Verify Setup

```bash
python src/main.py status
```

Expected output:
```
🎬 ShortFactory Status
========================================
  FFmpeg:       ✅ Available
  Whisper:      ✅ Available
  Config:       ✅ Loaded
  Clip Dir:     ✅ ./clips
  Output Dir:   ./output (will create)
```

---

## Quick Start

### 1. Add your clips

```bash
# Put video clips in the clips directory
mkdir -p clips
cp /path/to/your/movie/scenes/*.mp4 clips/
```

### 2. Run the pipeline

```bash
# Full automatic pipeline
python src/main.py batch --clip-dir ./clips --max 5

# Or step by step:
python src/main.py trends           # Fetch trending audio
python src/main.py clips index      # Index your clips
python src/main.py batch            # Generate shorts
```

### 3. Find your shorts

```bash
ls output/
# clip1_short_20260510_083000.mp4
# clip2_short_20260510_083015.mp4
```

---

## Architecture

```
┌─────────────┐
│  CLI / API   │  ← main.py, quickstart.py
├─────────────┤
│ Orchestrator │  ← Ties everything together
├──────┬──────┤
│      │      │
│  ┌───┴───┐ │
│  │ Trends │ │  ← TikTok, YouTube, Instagram scrapers
│  └───┬───┘ │
│  ┌───┴───┐ │
│  │ Clips  │ │  ← Index, tag, search, match
│  └───┬───┘ │
│  ┌───┴───┐ │
│  │  Subs  │ │  ← Whisper + ASS subtitle generation
│  └───┬───┘ │
│  ┌───┴────┐│
│  │Overlays││  ← Text, progress bar, emoji, watermark
│  └───┬────┘│
│  ┌───┴────┐│
│  │Assembly││  ← FFmpeg crop, scale, burn, mix, export
│  └────────┘│
└─────────────┘
```

---

## Module Reference

### Trend Detection (`src/trends/`)

Fetches trending audio from social platforms.

```python
from trends import TrendManager

manager = TrendManager(config)
trends = manager.fetch_all_trends()

for trend in trends:
    print(f"{trend.name} - Score: {trend.trend_score}/100")
    print(f"  Tags: {trend.tags}")
    
    # Download audio file
    path = manager.download_audio(trend)
```

**Sources:**
- `tiktok` — Scrapes TikTok discover/sounds pages
- `youtube_shorts` — Scrapes YouTube Shorts trending
- `instagram_reels` — Limited (uses fallback trending data)

**Caching:** Results cached in `./trending_audio/trend_cache.json`, refreshed every 6 hours by default.

### Clip Manager (`src/clips/`)

Indexes and manages your video clip database.

```python
from clips import ClipManager

manager = ClipManager(config)

# Index all clips in a directory
clips = manager.index_directory("./clips")

# Search clips
action_clips = manager.search(mood=["dramatic", "action"])
dialogue_clips = manager.search(scene_type=["dialogue"])

# Match clips to a trend
matched = manager.match_trend_to_clips(["dramatic", "intense"])
```

**Auto-tagging:** Clips are automatically tagged based on filename keywords:
- Mood: dramatic, funny, action, romantic, scary, sad, tense, happy, epic
- Genre: action, comedy, horror, scifi, drama, romance, fantasy
- Scene type: dialogue, action, reaction, montage

### Subtitle Generator (`src/subtitles/`)

Transcribes audio and generates styled subtitles.

```python
from subtitles import SubtitleGenerator

gen = SubtitleGenerator(config)

# Generate from video file
result = gen.generate_from_file("clip.mp4", "./output/subtitles")
# Returns: {"segments": 42, "files": {"ass": "...", "srt": "...", "transcript": "..."}}
```

**Styles:**
- `word_by_word` — Each word pops in, highlighted one at a time
- `karaoke` — Smooth color sweep across words
- `bold_highlight` — Current word bold + colored, rest dimmed
- `classic` — Standard subtitle display

### Overlay System (`src/overlays/`)

Composes visual overlay elements.

```python
from overlays import OverlayComposer

composer = OverlayComposer(config)

# Create individual overlays
hook = composer.create_hook_text("Wait for it... 😱", duration=5)
progress = composer.create_progress_bar(video_duration=30)
watermark = composer.create_watermark("@yourusername", video_duration=30)
emojis = composer.create_emoji_reactions(duration=30)

# Build default overlays from config
overlays = composer.build_default_overlays(
    video_duration=30,
    hook_text="This is insane 🔥",
    watermark="@yourusername"
)
```

### Video Assembly (`src/assembly/`)

FFmpeg-powered video composition.

```python
from assembly import QuickAssembler

assembler = QuickAssembler(config)

# Quick single short
output = assembler.make_short(
    clip_path="clip.mp4",
    output_dir="./output",
    trending_audio="trending_sound.mp3",
    subtitle_path="clip.ass",
    hook_text="Watch this 🔥",
    watermark="@you",
)

# Batch processing
outputs = assembler.make_batch(
    ["clip1.mp4", "clip2.mp4", "clip3.mp4"],
    output_dir="./output",
    trending_audio="trending.mp3"
)
```

---

## Configuration Guide

### Video Settings

```yaml
video:
  width: 1080           # 9:16 vertical
  height: 1920
  fps: 30               # 30fps standard
  codec: libx264        # H.264 for compatibility
  crf: 23               # Quality: 18 (best) → 28 (smallest)
  preset: medium         # Encoding speed: ultrafast → slow
  max_duration: 60       # TikTok max is 60s
  min_duration: 10
```

### Subtitle Styles

```yaml
subtitles:
  style: word_by_word    # word_by_word | karaoke | bold_highlight | classic
  font: Montserrat-Bold  # Any system font
  font_size: 52
  primary_color: "&H00FFFFFF"    # White (ASS format)
  highlight_color: "&H00FFFF00"  # Yellow highlight
  outline_width: 3
  position: bottom       # top | center | bottom
```

### Crop Modes

```yaml
crop:
  mode: smart            # smart | center | face_detect | manual
  smart_padding: 0.1     # Padding around detected subject
  face_detect_enabled: true
```

---

## API Usage

### Python API

```python
from src import Orchestrator
from src.utils.common import load_config

config = load_config("configs/viral.yaml")
orch = Orchestrator(config)

# Full pipeline
results = orch.run_full_pipeline(
    clip_dir="./clips",
    max_shorts=10,
    hook_text_template="This scene is unreal 🔥",
    watermark="@yourusername"
)

for r in results:
    if r.success:
        print(f"Generated: {r.output_path}")
```

### Programmatic (single video)

```python
from src.assembly import QuickAssembler
from src.utils.common import load_config

config = load_config()
assembler = QuickAssembler(config)

output = assembler.make_short(
    clip_path="clips/dramatic_scene.mp4",
    output_dir="./output",
    hook_text="POV: The most intense scene ever",
    watermark="@film.clips"
)
```

---

## Advanced Workflows

### Custom Clip Tags

```python
from clips import ClipManager

manager = ClipManager(config)

# Index with custom tags
clip = manager.index_clip("scenes/godfather_office.mp4", tags={
    "mood": ["dramatic", "tense"],
    "genre": ["crime", "drama"],
    "source": "The Godfather",
    "characters": ["Vito Corleone", "Michael"],
    "scene_type": ["dialogue"],
    "dialogue_keywords": ["offer", "refuse", "business"]
})
```

### Custom Overlay Chain

```python
from overlays import OverlayComposer, TextOverlay

composer = OverlayComposer(config)

# Custom text overlays timed to scene
overlays = [
    TextOverlay(
        text="Nobody expected this...",
        start_time=0, end_time=3,
        font_size=42, color="#FF0000"
    ),
    TextOverlay(
        text="THE PLOT TWIST",
        start_time=3, end_time=6,
        font_size=72, color="#FFFF00"
    ),
]
```

### Scheduled Batch Processing

```bash
# Crontab: Generate 10 shorts every morning at 6am
0 6 * * * cd /path/to/ShortFactory && python src/main.py batch --max 10 --no-trends
```

---

## Troubleshooting

### FFmpeg not found
```bash
sudo apt install ffmpeg
# Verify:
ffmpeg -version
```

### Whisper not found
```bash
pip install faster-whisper
# OR
pip install openai-whisper
```

### Subtitles not showing
- Check that the ASS file path doesn't contain special characters
- Verify font is installed: `fc-list | grep Montserrat`
- Try a system font: `DejaVuSans-Bold`

### Out of memory on Pi
- Use `preset: fast` or `ultrafast`
- Lower resolution: `width: 720, height: 1280`
- Reduce `max_concurrent` to 1
- Use `crf: 28` for smaller files

### Trend scraping fails
- Websites change their HTML frequently — the scrapers use fallback data
- Check your internet connection
- Try `--force` to bypass cache
- The system will always fall back to curated trending templates

---

Built with ❤️ by Pi on Raspberry Pi 5.
