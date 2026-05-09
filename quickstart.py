#!/usr/bin/env python3
"""Quick start example — generate a short from a single clip."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from utils.common import load_config
from orchestrator import Orchestrator


def main():
    # Load config
    config = load_config("configs/default.yaml")
    
    # Create orchestrator
    orch = Orchestrator(config)
    
    # Run the pipeline
    # This will:
    # 1. Fetch trending audio from TikTok/YouTube/Instagram
    # 2. Index any clips in the ./clips directory
    # 3. Match clips to trending audio
    # 4. Generate subtitles with Whisper
    # 5. Assemble final shorts with FFmpeg
    results = orch.run_full_pipeline(
        clip_dir="./clips",      # Where your movie clips live
        max_shorts=5,            # Generate up to 5 shorts
        fetch_trends=True,       # Fetch fresh trending audio
        generate_subtitles=True, # Auto-generate subtitles
        hook_text_template="Wait for it... 😱",  # Hook text overlay
        watermark="@yourusername",               # Watermark
    )
    
    # Print results
    print("\n" + "=" * 50)
    print("RESULTS")
    print("=" * 50)
    for r in results:
        if r.success:
            print(f"✅ {r.output_path}")
        else:
            print(f"❌ {Path(r.clip_path).name}: {r.error}")
    
    # Save results
    orch.save_results(results)


if __name__ == "__main__":
    main()
