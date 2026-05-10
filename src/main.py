#!/usr/bin/env python3
"""ShortFactory V2 — Autonomous short-form trending video generator.

Usage:
    python src/main.py [command] [options]

Commands:
    status          Show system status
    hunt            Search and download clips
    run             Run autonomous pipeline for a niche
    niche           Manage niche profiles (create, list, templates)
    audio           Manage audio sources and generate music
    trends          Fetch trending audio
    clips           Manage clip database
    subtitles       Generate subtitles for clips
    generate        Generate a single short manually

Examples:
    # List available niche templates
    python src/main.py niche templates

    # Create a niche from template
    python src/main.py niche create --name my_movie_clips --template movie_clips

    # Run autonomous pipeline
    python src/main.py run --niche my_movie_clips --count 5

    # Hunt for clips
    python src/main.py hunt --query "dramatic villain speech" --source clipcafe --download 3
"""

import sys
import argparse
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from utils.common import load_config, setup_logging, check_ffmpeg, check_whisper, ensure_dir


def cmd_status(args):
    """Show system status."""
    config = load_config(args.config)
    
    print("\n🎬 ShortFactory V2 — Status")
    print("=" * 45)
    
    print(f"  FFmpeg:        {'✅ Available' if check_ffmpeg() else '❌ Not found'}")
    print(f"  Whisper:       {'✅ Available' if check_whisper() else '❌ Not found'}")
    print(f"  Config:        {'✅ Loaded' if config else '❌ Missing'}")
    
    # Check sources
    from sources.manager import SourceManager
    sources = SourceManager(config)
    available = sources.get_available_sources()
    print(f"  Clip Sources:  {', '.join(available) if available else '❌ None configured'}")
    
    # Check niches
    from niche.manager import NicheManager
    niches = NicheManager()
    niche_list = niches.list_niches()
    print(f"  Niches:        {len(niche_list)} configured")
    
    # Clip dir
    clip_dir = Path(args.clip_dir or config.get("clips", {}).get("source_dir", "./clips"))
    print(f"  Clip Dir:      {'✅ ' + str(clip_dir) if clip_dir.exists() else '❌ Not found'}")
    
    # Downloads
    dl_dir = Path(config.get("download_dir", "./downloads"))
    dl_count = len(list(dl_dir.glob("*.mp4"))) if dl_dir.exists() else 0
    print(f"  Downloads:     {dl_count} clips in {dl_dir}")
    
    # Output
    output_dir = Path(args.output or config.get("batch", {}).get("output_dir", "./output"))
    out_count = len(list(output_dir.glob("*.mp4"))) if output_dir.exists() else 0
    print(f"  Output:        {out_count} shorts in {output_dir}")
    
    print()
    return 0


def cmd_niche(args):
    """Manage niche profiles."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from niche.manager import NicheManager, NICHE_TEMPLATES
    manager = NicheManager()
    
    action = args.niche_action or "list"
    
    if action == "list":
        niches = manager.list_niches()
        if not niches:
            print("\n  No niches configured. Create one with:")
            print("    python src/main.py niche create --name my_clips --template movie_clips")
            return 0
        
        print(f"\n  📋 {len(niches)} Niche(s):\n")
        for n in niches:
            print(f"  • {n.name} — {n.display_name}")
            print(f"    {n.description}")
            print(f"    Sources: {', '.join(n.clip_sources)} | "
                  f"Posts/day: {n.posts_per_day} | "
                  f"Style: {n.overlay_style}")
            print()
    
    elif action == "templates":
        print("\n  📋 Available Niche Templates:\n")
        for name, desc in manager.list_templates().items():
            print(f"  • {name:20s} — {desc}")
        print()
    
    elif action == "create":
        if not args.name:
            print("  Usage: niche create --name <niche_name> --template <template>")
            return 1
        
        template = args.template
        if not template:
            print(f"  Creating niche '{args.name}' without template (default settings)")
        
        niche = manager.create_niche(args.name, template=template)
        print(f"\n  ✅ Created niche: {niche.name}")
        print(f"     Display name: {niche.display_name}")
        print(f"     Sources: {', '.join(niche.clip_sources)}")
        print(f"     Posts/day: {niche.posts_per_day}")
    
    elif action == "show":
        if not args.name:
            print("  Usage: niche show --name <niche_name>")
            return 1
        niche = manager.get_niche(args.name)
        if not niche:
            print(f"  Niche '{args.name}' not found")
            return 1
        print(f"\n  📋 {niche.name} — {niche.display_name}")
        print(f"  {niche.description}")
        print(f"  Sources: {', '.join(niche.clip_sources)}")
        print(f"  Search queries: {', '.join(niche.search_queries[:5])}")
        print(f"  Moods: {', '.join(niche.moods)}")
        print(f"  Hooks: {len(niche.hook_templates)} templates")
        print(f"  Posts/day: {niche.posts_per_day} at {', '.join(niche.posting_times)}")
        print(f"  Max duration: {niche.max_clip_duration}s")
        print(f"  Hashtags: {' '.join(niche.hashtags[:5])}")
    
    return 0


def cmd_hunt(args):
    """Search and download clips."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from sources.manager import SourceManager
    sources = SourceManager(config)
    
    source = args.source or "clipcafe"
    
    print(f"\n🔍 Hunting clips: '{args.query}' on {source}")
    print("-" * 45)
    
    clips = sources.search(args.query, sources=[source], limit=args.limit or 10)
    
    if not clips:
        print("  No clips found.")
        return 1
    
    print(f"\n  Found {len(clips)} clips:\n")
    for i, clip in enumerate(clips, 1):
        lic_icon = {"cc0": "🟢", "cc_by": "🟢", "royalty_free": "🟡", 
                    "user_generated": "🟡", "copyright": "🔴"}.get(clip.license, "⚪")
        print(f"  {i}. {lic_icon} {clip.title}")
        print(f"     Duration: {clip.duration:.0f}s | Source: {clip.source} | License: {clip.license}")
        if clip.movie_title:
            print(f"     Movie: {clip.movie_title}")
        if clip.transcript:
            preview = clip.transcript[:80] + ("..." if len(clip.transcript) > 80 else "")
            print(f"     Quote: \"{preview}\"")
        print()
    
    # Download if requested
    if args.download and args.download > 0:
        print(f"  📥 Downloading {args.download} clip(s)...")
        for clip in clips[:args.download]:
            path = sources.download(clip)
            if path:
                print(f"     ✅ {Path(path).name}")
            else:
                print(f"     ❌ Failed to download: {clip.title}")
    
    return 0


def cmd_run(args):
    """Run autonomous pipeline."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from v2 import ShortFactoryV2
    factory = ShortFactoryV2(config)
    
    niche = args.niche
    count = args.count or 5
    
    print(f"\n🚀 Running ShortFactory V2")
    print(f"   Niche: {niche}")
    print(f"   Count: {count}")
    print()
    
    results = factory.run(niche, count)
    
    if not results:
        print("\n  No shorts generated. Check your niche configuration and clip sources.")
        return 1
    
    print(f"\n{'='*50}")
    print(f"RESULTS — {sum(1 for r in results if r.success)}/{len(results)} successful\n")
    
    for r in results:
        icon = "✅" if r.success else "❌"
        print(f"  {icon} {r.title}")
        if r.output_path:
            print(f"     → {r.output_path}")
        print(f"     Fair Use: {r.fair_use_score:.0f}/100 ({r.risk_level} risk) | "
              f"Monetize: {'Yes' if r.can_monetize else 'No'}")
        if r.error:
            print(f"     Error: {r.error}")
        print()
    
    return 0


def cmd_trends(args):
    """Fetch trending audio."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from trends.fetcher import TrendManager
    manager = TrendManager(config)
    
    print("\n📡 Fetching trending audio...")
    trends = manager.fetch_all_trends(force=args.force)
    
    if not trends:
        print("  No trends found.")
        return 1
    
    print(f"\n  {len(trends)} trending audio tracks:\n")
    for i, t in enumerate(trends[:20], 1):
        print(f"  {i:2d}. [{t.source}] {t.name} (Score: {t.trend_score})")
    
    return 0


def cmd_generate(args):
    """Generate a single short manually."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    if not args.input:
        print("  Usage: generate --input <video_file>")
        return 1
    
    from assembly.engine import QuickAssembler
    assembler = QuickAssembler(config)
    
    output_dir = args.output or config.get("batch", {}).get("output_dir", "./output")
    
    try:
        output = assembler.make_short(
            clip_path=args.input,
            output_dir=output_dir,
            trending_audio=args.audio,
            hook_text=args.hook,
            watermark=args.watermark,
            subtitle_path=args.subtitle,
        )
        print(f"\n  ✅ Created: {output}")
        return 0
    except Exception as e:
        print(f"\n  ❌ Failed: {e}")
        return 1


def cmd_subtitles(args):
    """Generate subtitles."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    if not args.files:
        print("  Usage: subtitles <file1> [file2] ...")
        return 1
    
    from subtitles.generator import SubtitleGenerator
    gen = SubtitleGenerator(config)
    output_dir = args.output or "./output/subtitles"
    
    for f in args.files:
        result = gen.generate_from_file(f, output_dir)
        print(f"  {f}: {result['segments']} segments")
    
    return 0


def cmd_audio(args):
    """Manage audio sources."""
    config = load_config(args.config)
    setup_logging(args.verbose)
    
    from sources.audio import AudioSourceManager
    audio_mgr = AudioSourceManager(config)
    
    action = args.audio_action or "list"
    
    if action == "list":
        sources = audio_mgr.list_sources()
        print("\n🎵 Audio Sources:\n")
        for s in sources:
            icon = "✅" if s["configured"] else "⚪"
            print(f"  {icon} {s['name']} — {s['description']}")
            print(f"     Cost: {s['cost']}")
            print(f"     License: {s['license']}")
            print(f"     Copyright safe: {'Yes' if s['copyright_safe'] else '⚠️ See notes'}")
            if s['notes']:
                print(f"     Notes: {s['notes']}")
            print()
    
    elif action == "generate":
        if not args.prompt:
            print("  Usage: audio generate --prompt 'epic cinematic tension' [--source suno]")
            return 1
        
        source = args.source or "suno"
        duration = args.duration or 30
        
        print(f"\n🎵 Generating {duration}s track via {source}...")
        print(f"   Prompt: {args.prompt}")
        
        tracks = audio_mgr.generate_track(args.prompt, duration, source)
        
        if tracks:
            for t in tracks:
                print(f"\n  ✅ {t.title}")
                if t.download_url:
                    print(f"     Download URL: {t.download_url}")
                if t.prompt_used:
                    print(f"     Prompt: {t.prompt_used}")
        else:
            print("  No tracks generated. Check API configuration.")
    
    elif action == "workflow":
        mood = args.prompt or "epic"
        workflows = audio_mgr.get_recommended_workflow(mood)
        print(f"\n🎵 Audio Workflows for '{mood}' vibe:\n")
        for name, wf in workflows.items():
            icon = "✅" if "RECOMMENDED" in str(wf.get('steps', '')) else ("⚠️" if "risky" in name else "💡")
            print(f"  {icon} {name.upper().replace('_', ' ')}")
            print(f"     Method: {wf['method']}")
            print(f"     Copyright risk: {wf['copyright_risk']}")
            print(f"     Monetizable: {'Yes' if wf['monetizable'] else 'No'}")
            for step in wf['steps']:
                print(f"     {step}")
            print()
    
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="ShortFactory V2 — Autonomous Short-Form Video Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument("--config", default=None, help="Config file path")
    parser.add_argument("--clip-dir", default=None, help="Clip directory")
    parser.add_argument("--output", default=None, help="Output directory")
    parser.add_argument("--verbose", action="store_true", help="Verbose logging")
    
    subparsers = parser.add_subparsers(dest="command")
    
    # status
    subparsers.add_parser("status", help="Show system status")
    
    # niche
    niche_p = subparsers.add_parser("niche", help="Manage niche profiles")
    niche_p.add_argument("niche_action", nargs="?", default="list",
                         choices=["list", "templates", "create", "show"])
    niche_p.add_argument("--name", help="Niche name")
    niche_p.add_argument("--template", help="Template name")
    
    # hunt
    hunt_p = subparsers.add_parser("hunt", help="Search and download clips")
    hunt_p.add_argument("--query", "-q", required=True, help="Search query")
    hunt_p.add_argument("--source", "-s", default="clipcafe", help="Clip source")
    hunt_p.add_argument("--limit", type=int, default=10, help="Max results")
    hunt_p.add_argument("--download", "-d", type=int, default=0, help="Download N clips")
    
    # run
    run_p = subparsers.add_parser("run", help="Run autonomous pipeline")
    run_p.add_argument("--niche", "-n", required=True, help="Niche name")
    run_p.add_argument("--count", "-c", type=int, default=5, help="Number of shorts")
    
    # trends
    trends_p = subparsers.add_parser("trends", help="Fetch trending audio")
    trends_p.add_argument("--force", action="store_true")
    
    # generate
    gen_p = subparsers.add_parser("generate", help="Generate a single short")
    gen_p.add_argument("--input", "-i", help="Input video")
    gen_p.add_argument("--audio", "-a", help="Audio file")
    gen_p.add_argument("--subtitle", "-s", help="Subtitle file")
    gen_p.add_argument("--hook", help="Hook text")
    gen_p.add_argument("--watermark", help="Watermark text")
    
    # subtitles
    subs_p = subparsers.add_parser("subtitles", help="Generate subtitles")
    subs_p.add_argument("files", nargs="*")
    
    # audio
    audio_p = subparsers.add_parser("audio", help="Manage audio sources")
    audio_p.add_argument("audio_action", nargs="?", default="list",
                         choices=["list", "generate", "workflow"])
    audio_p.add_argument("--prompt", "-p", help="Music generation prompt or vibe")
    audio_p.add_argument("--source", "-s", default="suno", help="Audio source")
    audio_p.add_argument("--duration", "-d", type=float, default=30, help="Duration")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    commands = {
        "status": cmd_status,
        "niche": cmd_niche,
        "hunt": cmd_hunt,
        "run": cmd_run,
        "trends": cmd_trends,
        "generate": cmd_generate,
        "subtitles": cmd_subtitles,
        "audio": cmd_audio,
    }
    
    return commands.get(args.command, lambda a: 1)(args)


if __name__ == "__main__":
    sys.exit(main())
