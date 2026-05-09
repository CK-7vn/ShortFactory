# 🎬 ShortFactory

**Automated short-form trending video generator.**

Feed it movie clips → it detects trends → generates viral-style shorts with audio, subtitles, and overlays.

## What It Does

1. **Trend Detection** — Scrapes trending audio/sounds from TikTok & Reels
2. **Clip Management** — Tags and indexes your movie clip database
3. **Smart Matching** — AI matches trending audio to relevant clips
4. **Subtitle Generation** — Whisper-powered word-by-word animated subtitles
5. **Video Assembly** — FFmpeg crops, overlays, mixes audio, burns subtitles
6. **Overlay System** — Dynamic text, emojis, progress bars, and visual hooks
7. **Batch Processing** — Generate dozens of shorts unattended

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the full pipeline
python src/main.py --config configs/default.yaml

# Or run individual steps:
python src/main.py trends          # Fetch trending audio
python src/main.py clips index     # Index your clip library
python src/main.py generate        # Generate shorts
python src/main.py batch           # Batch process all matched clips
```

## Project Structure

```
ShortFactory/
├── src/
│   ├── main.py              # CLI entry point
│   ├── trends/              # Trend detection & audio fetching
│   ├── clips/               # Clip database management
│   ├── subtitles/           # Whisper → styled subtitles
│   ├── assembly/            # FFmpeg video assembly engine
│   ├── overlays/            # Dynamic overlay generation
│   └── utils/               # Shared utilities
├── configs/                 # YAML configs for styling, trends, etc.
├── templates/               # Overlay templates (SVG, PNG)
├── output/                  # Generated shorts land here
├── logs/                    # Processing logs
└── tests/                   # Test suite
```

## Requirements

- Python 3.9+
- FFmpeg (with libass, libfreetype)
- Whisper (openai-whisper or faster-whisper)
- ~2GB RAM minimum (Pi 5 handles it fine)

## Configuration

Edit `configs/default.yaml` to customize:
- Video resolution and framerate
- Subtitle style (font, color, animation)
- Overlay types and positions
- Trend sources and filters
- Output format and quality

Built with ❤️ by Pi on the Raspberry Pi.
