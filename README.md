# ShortFactory v2 — Autonomous Short-Form Video Engine

**Fully autonomous: finds clips, edits them copyright-safe, generates shorts, ready to upload.**

## What Changed from v1

v1 was "process a folder of clips." v2 is **"I'll go find the clips myself."**

The LLM brain decides what to search for based on your niche, downloads from clip sources,
applies copyright-safe transforms, and generates polished shorts.

## Quick Start

```bash
# Set up a niche
python src/main.py niche create --name "movie_reactions" --template movie_clips

# Run autonomous mode (finds clips, edits, outputs shorts)
python src/main.py run --niche movie_reactions --count 5

# Or just search and download clips
python src/main.py hunt --query "dramatic villain monologue" --source clipcafe --download 5

# Generate a short from a downloaded clip
python src/main.py generate --clip ./downloads/clip_001.mp4 --style viral
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    THE BRAIN (LLM)                       │
│  Decides what to search, how to edit, what hooks to use  │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐  │
│  │  Niche    │  │  Clip    │  │  Copyright Guard     │  │
│  │  Manager  │  │  Sources │  │  ┌────────────────┐  │  │
│  │          │  │          │  │  │ Transform Rules │  │  │
│  │ - Profile│  │- clip.cafe│  │  │ Fair Use Score  │  │  │
│  │ - Calendar│ │- Medal.tv│  │  │ Duration Limits │  │  │
│  │ - Style  │  │- Pexels  │  │  │ Audio Rules     │  │  │
│  │ - Hooks  │  │- YouTube │  │  │ Edit Requirements│  │  │
│  └────┬─────┘  └────┬─────┘  │  └────────────────┘  │  │
│       │             │        └──────────┬───────────┘  │
│       └──────┬──────┘                   │              │
│              ▼                          │              │
│  ┌───────────────────┐                 │              │
│  │  Clip Processor   │◄────────────────┘              │
│  │  - Download       │                                │
│  │  - Analyze        │                                │
│  │  - Tag            │                                │
│  │  - Transcribe     │                                │
│  └────────┬──────────┘                                │
│           ▼                                           │
│  ┌───────────────────┐                                │
│  │  Video Assembler  │                                │
│  │  - Crop/scale     │                                │
│  │  - Burn subtitles │                                │
│  │  - Add overlays   │                                │
│  │  - Mix audio      │                                │
│  │  - Copyright-safe │                                │
│  │    transforms     │                                │
│  └────────┬──────────┘                                │
│           ▼                                           │
│  ┌───────────────────┐                                │
│  │  Output Queue     │                                │
│  │  - Ready shorts   │                                │
│  │  - Metadata       │                                │
│  │  - Posting sched  │                                │
│  └───────────────────┘                                │
└─────────────────────────────────────────────────────────┘
```

## Copyright Safety System

ShortFactory has a built-in **Copyright Guard** that applies transforms to make content
more likely to qualify as fair use:

1. **Duration limits** — Clips kept short (5-15s ideal, max 30s)
2. **Visual transforms** — Crop, zoom, mirror, speed changes, color shifts
3. **Audio transforms** — Pitch shift, replace audio, lower original volume, add commentary layer
4. **Overlay requirements** — Must have subtitles + at least one overlay (hook text, progress bar)
5. **Transformative editing** — Reorder clips, add context/commentary, visual framing
6. **Fair use score** — Each output gets scored 0-100 on how transformative it is

### ⚠️ Important Legal Note

No automated system can guarantee protection from copyright claims. Fair use is determined
by courts on a case-by-case basis. This tool applies best-practice transforms that successful
channels use, but YOU are responsible for the content you publish. Consider:
- Using public domain / Creative Commons content when possible
- Adding your own commentary or reaction
- Focusing on critique, review, parody, or educational use cases
- Consulting a lawyer for commercial channels

## Clip Sources

| Source | Type | Cost | API |
|--------|------|------|-----|
| **clip.cafe** | Movie/TV clips | $5/mo PRO | ✅ REST API |
| **Medal.tv** | Gameplay clips | Free (rate limited) | ✅ REST API |
| **Pexels** | Stock video | Free | ✅ REST API |
| **Pixabay** | Stock video | Free | ✅ REST API |
| **YouTube CC** | Various (CC-BY) | Free | ⚠️ Scraping |

## Niche Modes

Create niche profiles that define the content style:

- **movie_clips** — Dramatic movie moments with captions
- **gameplay_funny** — Funny gaming clips with reactions
- **motivational** — Inspirational movie speeches + quotes
- **horror** — Scary scenes with suspense editing
- **custom** — Define your own niche profile

Built with ❤️ by Pi on Raspberry Pi 5.
