#!/usr/bin/env python3
"""Test script for HyperFrames integration."""

import sys
import logging
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from hyperframes.bridge import HyperFramesBridge, SceneConfig
from hyperframes.svg_library import SVGLibrary
from hyperframes.templates import EDUCATIONAL_SKETCH_TEMPLATE, list_templates

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_hyperframes")


def test_svg_library():
    """Test SVG library retrieval."""
    logger.info("\n" + "="*60)
    logger.info("Testing SVG Library")
    logger.info("="*60)
    
    # Test getting sketches
    test_descriptions = [
        "router sending wifi signals",
        "brain thinking about ideas",
        "light bulb innovation",
        "computer processing data",
        "success and achievement",
    ]
    
    for desc in test_descriptions:
        svg = SVGLibrary.get_sketch(desc)
        logger.info(f"  ✓ '{desc}' -> {len(svg)} chars of SVG")
    
    # List all available sketches
    sketches = SVGLibrary.list_available_sketches()
    logger.info(f"\n  Total available sketches: {len(sketches)}")
    logger.info(f"  Examples: {', '.join(sketches[:10])}...")
    
    return True


def test_templates():
    """Test template loading."""
    logger.info("\n" + "="*60)
    logger.info("Testing Templates")
    logger.info("="*60)
    
    templates = list_templates()
    logger.info(f"  Available templates: {templates}")
    
    logger.info(f"\n  Educational Sketch Template:")
    for key, value in EDUCATIONAL_SKETCH_TEMPLATE.items():
        logger.info(f"    {key}: {value}")
    
    return True


def test_bridge_initialization():
    """Test HyperFrames bridge initialization."""
    logger.info("\n" + "="*60)
    logger.info("Testing HyperFrames Bridge Initialization")
    logger.info("="*60)
    
    config = {
        "compositions_dir": "./compositions",
        "output_dir": "./output",
    }
    
    bridge = HyperFramesBridge(config)
    logger.info("  ✓ Bridge initialized successfully")
    
    return bridge


def test_generate_composition():
    """Test generating a composition from scene data."""
    logger.info("\n" + "="*60)
    logger.info("Testing Composition Generation")
    logger.info("="*60)
    
    # Create sample scenes about WiFi
    scenes = [
        SceneConfig(
            hook="WiFi is basically invisible magic... right?",
            heading="How WiFi Works",
            body="Let me show you the invisible waves connecting everything.",
            svg=SVGLibrary.get_sketch("router wifi signal"),
            start_time=0.0,
            duration=7.0
        ),
        SceneConfig(
            hook="",
            heading="Radio Waves",
            body="Your router sends invisible radio waves in all directions.",
            svg=SVGLibrary.get_sketch("router radio waves"),
            start_time=7.0,
            duration=10.0
        ),
        SceneConfig(
            hook="",
            heading="Through Walls",
            body="These waves pass through walls and furniture like light through glass.",
            svg=SVGLibrary.get_sketch("signal through walls"),
            start_time=17.0,
            duration=10.0
        ),
        SceneConfig(
            hook="",
            heading="Caught!",
            body="Your phone antenna catches these waves and converts them to data.",
            svg=SVGLibrary.get_sketch("phone device"),
            start_time=27.0,
            duration=12.0
        ),
        SceneConfig(
            hook="",
            heading="Back & Forth",
            body="Data zips back and forth at the speed of light. Magic, right?",
            svg=SVGLibrary.get_sketch("flow arrows"),
            start_time=39.0,
            duration=12.0
        ),
        SceneConfig(
            hook="",
            heading="Want More?",
            body="Follow for more tech explained in 60 seconds!",
            svg=SVGLibrary.CHECK_MARK,
            start_time=51.0,
            duration=9.0
        ),
    ]
    
    logger.info(f"  Created {len(scenes)} scenes")
    
    # Initialize bridge
    config = {
        "compositions_dir": "./compositions",
        "output_dir": "./output",
    }
    bridge = HyperFramesBridge(config)
    
    # Generate composition
    try:
        composition_path = bridge.generate_composition(
            scenes,
            template="educational_sketch",
            title="wifi_test"
        )
        logger.info(f"  ✓ Composition generated: {composition_path}")
        
        # Check if file exists
        if Path(composition_path).exists():
            logger.info(f"  ✓ File exists and is readable")
            return composition_path
        else:
            logger.error(f"  ✗ File not found: {composition_path}")
            return None
            
    except Exception as e:
        logger.error(f"  ✗ Failed to generate composition: {e}")
        import traceback
        traceback.print_exc()
        return None


def test_hyperframes_render(composition_path: str):
    """Test actual HyperFrames rendering."""
    logger.info("\n" + "="*60)
    logger.info("Testing HyperFrames Render")
    logger.info("="*60)
    
    if not composition_path or not Path(composition_path).exists():
        logger.error("  ✗ Composition file not found, skipping render test")
        return None
    
    config = {
        "compositions_dir": "./compositions",
        "output_dir": "./output",
    }
    bridge = HyperFramesBridge(config)
    
    output_path = "./output/wifi_test_render.mp4"
    
    try:
        logger.info(f"  Starting render (this may take 1-2 minutes)...")
        result_path = bridge.render(
            composition_path,
            output_path,
            fps=30,
            quality="high"
        )
        
        if Path(result_path).exists():
            file_size = Path(result_path).stat().st_size / (1024 * 1024)  # MB
            logger.info(f"  ✓ Render successful!")
            logger.info(f"    Output: {result_path}")
            logger.info(f"    Size: {file_size:.2f} MB")
            return result_path
        else:
            logger.error(f"  ✗ Render failed - output file not found")
            return None
            
    except Exception as e:
        logger.error(f"  ✗ Render failed: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """Run all tests."""
    logger.info("\n" + "="*60)
    logger.info("HyperFrames Integration Test Suite")
    logger.info("="*60)
    
    results = {}
    
    # Test 1: SVG Library
    try:
        results["svg_library"] = test_svg_library()
    except Exception as e:
        logger.error(f"SVG Library test failed: {e}")
        results["svg_library"] = False
    
    # Test 2: Templates
    try:
        results["templates"] = test_templates()
    except Exception as e:
        logger.error(f"Templates test failed: {e}")
        results["templates"] = False
    
    # Test 3: Bridge Initialization
    try:
        bridge = test_bridge_initialization()
        results["bridge_init"] = bridge is not None
    except Exception as e:
        logger.error(f"Bridge init test failed: {e}")
        results["bridge_init"] = False
    
    # Test 4: Composition Generation
    composition_path = None
    try:
        composition_path = test_generate_composition()
        results["composition"] = composition_path is not None
    except Exception as e:
        logger.error(f"Composition generation test failed: {e}")
        results["composition"] = False
    
    # Test 5: HyperFrames Render (optional, takes time)
    if composition_path:
        logger.info("\n" + "="*60)
        logger.info("Render Test")
        logger.info("This will take 1-2 minutes. Press Ctrl+C to skip.")
        logger.info("="*60)
        
        try:
            render_result = test_hyperframes_render(composition_path)
            results["render"] = render_result is not None
        except KeyboardInterrupt:
            logger.info("\n  Render test skipped by user")
            results["render"] = None
        except Exception as e:
            logger.error(f"Render test failed: {e}")
            results["render"] = False
    else:
        results["render"] = None
    
    # Summary
    logger.info("\n" + "="*60)
    logger.info("Test Summary")
    logger.info("="*60)
    
    for test_name, result in results.items():
        if result is True:
            status = "✅ PASS"
        elif result is False:
            status = "❌ FAIL"
        else:
            status = "⏭️  SKIP"
        logger.info(f"  {test_name:20s} {status}")
    
    passed = sum(1 for r in results.values() if r is True)
    failed = sum(1 for r in results.values() if r is False)
    skipped = sum(1 for r in results.values() if r is None)
    
    logger.info(f"\n  Total: {passed} passed, {failed} failed, {skipped} skipped")
    
    if failed == 0 and skipped == 0:
        logger.info("\n  🎉 All tests passed!")
        return 0
    elif failed == 0:
        logger.info(f"\n  ✅ All critical tests passed! ({skipped} optional tests skipped)")
        return 0
    else:
        logger.info(f"\n  ❌ {failed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
