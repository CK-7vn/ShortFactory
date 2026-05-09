#!/usr/bin/env python3
"""ShortFactory — Automated short-form trending video generator.

Usage:
    python src/main.py [command] [options]

Commands:
    trends          Fetch trending audio
    clips           Manage clip database (index, list, search, stats)
    subtitles       Generate subtitles for clips
    generate        Generate a single short
    batch           Run full batch pipeline
    status          Show system status and dependencies

Options:
    --config PATH   Configuration file (default: configs/default.yaml)
    --clip-dir DIR  Clip source directory
    --output DIR    Output directory
    --max N         Maximum number of shorts to generate
    --no-trends     Skip trend fetching
    --no-subs       Skip subtitle generation
    --hook TEXT     Hook text overlay
    --watermark TEXT Watermark text
    --verbose       Enable verbose logging
    --help          Show this help message
"""

import sys
import argparse
import logging
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from utils.common import load_config, setup_logging, check_ffmpeg, check_whisper, ensure_dir


def cmd_status(args):
    """Show system status."""
    print("\n🎬 ShortFactory Status")
    print("=" * 40)
    
    # FFmpeg
    ffmpeg_ok = check_ffmpeg()
    print(f"  FFmpeg:       {'✅ Available' if ffmpeg_ok else '❌ Not found'}")
    
    # Whisper
    whisper_ok = check_whisper()
    print(f"  Whisper:      {'✅ Available' if whisper_ok else '❌ Not found'}")
    
    # Config
    config = load_config(args.config)
    print(f"  Config:       {'✅ Loaded' if config else '❌ Missing'}")
    
    # Clip directory
    clip_dir = Path(args.clip_dir or config.get("clips", {}).get("source_dir", "./clips"))
    print(f"  Clip Dir:     {'✅ ' + str(clip_dir) if clip_dir.exists() else '❌ Not found: ' + str(clip_dir)}")
    
    # Output directory
    output_dir = Path(args.output or config.get("batch", {}).get("output_dir", "./output"))
    print(f"  Output Dir:   {output_dir} {'(exists)' if output_dir.exists() else '(will create)'}")
    
    print()
    return 0


def cmd_trends(args):
    """Fetch and display trending audio."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from trends.fetcher import TrendManager
    manager = TrendManager(config)
    
    print("\n📡 Fetching trending audio...")
    trends = manager.fetch_all_trends(force=args.force)
    
    if not trends:
        print("  No trends found. Try again later.")
        return 1
    
    print(f"\n  Found {len(trends)} trending audio tracks:\n")
    for i, trend in enumerate(trends[:20], 1):
        print(f"  {i:2d}. [{trend.source}] {trend.name}")
        print(f"      Score: {trend.trend_score}/100  Tags: {', '.join(trend.tags) if trend.tags else 'none'}")
        if trend.uses_count:
            print(f"      Uses: {trend.uses_count:,}")
        print()
    
    return 0


def cmd_clips(args):
    """Manage clip database."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from clips.manager import ClipManager
    manager = ClipManager(config)
    
    clip_action = args.clip_action or "list"
    
    if clip_action == "index":
        print(f"\n🎬 Indexing clips in {args.clip_dir or config.get('clips', {}).get('source_dir', './clips')}...")
        clips = manager.index_directory(args.clip_dir)
        print(f"  Indexed {len(clips)} clips")
        for clip in clips[:10]:
            print(f"  - {clip.filename} ({clip.duration:.1f}s, {clip.width}x{clip.height}, {', '.join(clip.mood)})")
        if len(clips) > 10:
            print(f"  ... and {len(clips) - 10} more")
    
    elif clip_action == "list":
        clips = manager.list_clips()
        if not clips:
            print("  No clips indexed. Run 'clips index' first.")
            return 1
        print(f"\n  {len(clips)} clips in database:\n")
        for i, clip in enumerate(clips, 1):
            print(f"  {i}. {clip.filename}")
            print(f"     {clip.width}x{clip.height}, {clip.duration:.1f}s")
            print(f"     Mood: {', '.join(clip.mood)}  Genre: {', '.join(clip.genre)}")
            print()
    
    elif clip_action == "search":
        if not args.query:
            print("  Usage: clips search --query 'action funny'")
            return 1
        results = manager.search(args.query)
        print(f"\n  Found {len(results)} clips matching '{args.query}':\n")
        for clip in results:
            print(f"  - {clip.filename} ({clip.duration:.1f}s)")
    
    elif clip_action == "stats":
        stats = manager.get_stats()
        print("\n  📊 Clip Database Stats:")
        print(f"     Total clips:    {stats['total_clips']}")
        print(f"     Total duration: {stats['total_duration']:.0f}s ({stats['total_duration']/60:.1f}min)")
        print(f"     Vertical:       {stats['vertical_clips']}")
        print(f"     Horizontal:     {stats['horizontal_clips']}")
        print(f"     Avg duration:   {stats['avg_duration']:.1f}s")
        print(f"     Genres:         {', '.join(stats['genres'])}")
        print(f"     Moods:          {', '.join(stats['moods'])}")
    
    return 0


def cmd_subtitles(args):
    """Generate subtitles for clips."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    if not args.files:
        print("  Usage: subtitles <video_file1> [video_file2] ...")
        return 1
    
    from subtitles.generator import SubtitleGenerator
    gen = SubtitleGenerator(config)
    
    output_dir = args.output or config.get("batch", {}).get("output_dir", "./output")
    
    for filepath in args.files:
        print(f"\n📝 Generating subtitles for {filepath}...")
        result = gen.generate_from_file(filepath, str(Path(output_dir) / "subtitles"))
        print(f"  Segments: {result['segments']}")
        for fmt, path in result.get('files', {}).items():
            print(f"  {fmt}: {path}")
    
    return 0


def cmd_generate(args):
    """Generate a single short video."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    if not args.input:
        print("  Usage: generate --input <video_file> [--audio <trending_audio>]")
        return 1
    
    from assembly.engine import QuickAssembler
    assembler = QuickAssembler(config)
    
    output_dir = args.output or config.get("batch", {}).get("output_dir", "./output")
    
    print(f"\n🎥 Generating short from {args.input}...")
    try:
        output = assembler.make_short(
            clip_path=args.input,
            output_dir=output_dir,
            trending_audio=args.audio,
            hook_text=args.hook,
            watermark=args.watermark,
            subtitle_path=args.subtitle,
            trim_start=args.trim_start or 0,
            trim_end=args.trim_end,
        )
        print(f"  ✅ Created: {output}")
        return 0
    except Exception as e:
        print(f"  ❌ Failed: {e}")
        return 1


def cmd_batch(args):
    """Run full batch pipeline."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from orchestrator import Orchestrator
    orch = Orchestrator(config)
    
    print("\n🚀 Running ShortFactory batch pipeline...")
    print("=" * 50)
    
    results = orch.run_full_pipeline(
        clip_dir=args.clip_dir,
        max_shorts=args.max or 10,
        fetch_trends=not args.no_trends,
        generate_subtitles=not args.no_subs,
        hook_text_template=args.hook,
        watermark=args.watermark,
    )
    
    orch.save_results(results)
    
    print("\n📋 Results:")
    for r in results:
        status = "✅" if r.success else "❌"
        print(f"  {status} {Path(r.clip_path).name} + {r.trend_name}")
        if r.output_path:
            print(f"     → {r.output_path}")
        if r.error:
            print(f"     Error: {r.error}")
    
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="ShortFactory — Automated short-form video generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument("--config", default=None, help="Config file path")
    parser.add_argument("--clip-dir", default=None, help="Clip source directory")
    parser.add_argument("--output", default=None, help="Output directory")
    parser.add_argument("--max", type=int, default=10, help="Max shorts to generate")
    parser.add_argument("--hook", default=None, help="Hook text overlay")
    parser.add_argument("--watermark", default=None, help="Watermark text")
    parser.add_argument("--verbose", action="store_true", help="Verbose logging")
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # status
    subparsers.add_parser("status", help="Show system status")
    
    # trends
    trends_p = subparsers.add_parser("trends", help="Fetch trending audio")
    trends_p.add_argument("--force", action="store_true", help="Force refresh")
    
    # clips
    clips_p = subparsers.add_parser("clips", help="Manage clips")
    clips_p.add_argument("clip_action", nargs="?", default="list", 
                         choices=["index", "list", "search", "stats"])
    clips_p.add_argument("--query", default=None, help="Search query")
    
    # subtitles
    subs_p = subparsers.add_parser("subtitles", help="Generate subtitles")
    subs_p.add_argument("files", nargs="*", help="Video files to transcribe")
    
    # generate
    gen_p = subparsers.add_parser("generate", help="Generate a single short")
    gen_p.add_argument("--input", "-i", help="Input video file")
    gen_p.add_argument("--audio", "-a", help="Trending audio file")
    gen_p.add_argument("--subtitle", "-s", help="Subtitle file (ASS/SRT)")
    gen_p.add_argument("--trim-start", type=float, help="Trim start (seconds)")
    gen_p.add_argument("--trim-end", type=float, help="Trim end (seconds)")
    
    # batch
    batch_p = subparsers.add_parser("batch", help="Run full batch pipeline")
    batch_p.add_argument("--no-trends", action="store_true", help="Skip trend fetching")
    batch_p.add_argument("--no-subs", action="store_true", help="Skip subtitle generation")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    commands = {
        "status": cmd_status,
        "trends": cmd_trends,
        "clips": cmd_clips,
        "subtitles": cmd_subtitles,
        "generate": cmd_generate,
        "batch": cmd_batch,
    }
    
    handler = commands.get(args.command)
    if handler:
        return handler(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
