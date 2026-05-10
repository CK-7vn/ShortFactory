"""Template definitions for HyperFrames compositions."""

# Educational sketch template - whiteboard style
EDUCATIONAL_SKETCH_TEMPLATE = {
    "name": "educational_sketch",
    "width": 1080,
    "height": 1920,
    "default_duration": 60,
    "font_heading": "Permanent Marker",
    "font_body": "Caveat",
    "bg_color": "#FEFCF3",
    "subtitle_style": "word_by_word",
    "overlay_style": "sketch",
    "audio_preference": "tts",
}

# Available templates
TEMPLATES = {
    "educational_sketch": EDUCATIONAL_SKETCH_TEMPLATE,
}

def get_template(name: str) -> dict:
    """Get a template by name."""
    return TEMPLATES.get(name, EDUCATIONAL_SKETCH_TEMPLATE)

def list_templates() -> list[str]:
    """List all available template names."""
    return list(TEMPLATES.keys())
