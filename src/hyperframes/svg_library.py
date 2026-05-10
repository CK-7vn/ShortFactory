"""SVG sketch library for educational content."""

from typing import Optional
import random


class SVGLibrary:
    """Library of pre-built SVG sketches for common educational concepts."""
    
    # Router with radio waves
    ROUTER_WAVES = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-path" d="M200,50 L200,100" />
  <rect class="sketch-fill" x="180" y="100" width="40" height="60" rx="5" />
  <circle class="sketch-fill" cx="200" cy="130" r="8" />
  <path class="sketch-path" d="M200,160 Q150,200 100,180" />
  <path class="sketch-path" d="M200,160 Q250,200 300,180" />
  <path class="sketch-path" d="M200,160 Q200,220 200,250" />
</svg>
"""

    # Brain with thought
    BRAIN_THOUGHT = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-fill" d="M200,80 Q240,80 260,100 Q280,130 260,160 Q280,200 240,220 Q200,240 160,220 Q120,200 140,160 Q120,130 140,100 Q160,80 200,80" fill="#fef3c7" />
  <circle class="sketch-fill" cx="260" cy="100" r="15" />
  <circle class="sketch-fill" cx="280" cy="80" r="10" />
  <circle class="sketch-fill" cx="300" cy="65" r="6" />
  <path class="sketch-path" d="M180,140 Q200,150 220,140" />
  <path class="sketch-path" d="M175,160 Q200,170 225,160" />
  <path class="sketch-path" d="M180,180 Q200,190 220,180" />
</svg>
"""

    # Light bulb idea
    LIGHT_BULB = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-fill" d="M200,60 Q250,60 270,110 Q280,150 240,180 L240,220 L160,220 L160,180 Q120,150 130,110 Q150,60 200,60" fill="#fef3c7" />
  <rect class="sketch-fill" x="165" y="220" width="70" height="15" rx="2" fill="#d4d4d4" />
  <rect class="sketch-fill" x="170" y="235" width="60" height="10" rx="2" fill="#d4d4d4" />
  <path class="sketch-path" d="M200,120 Q220,120 220,140 Q220,160 200,160 Q180,160 180,140 Q180,120 200,120" />
  <path class="sketch-path" d="M250,50 L270,30" />
  <path class="sketch-path" d="M280,70 L310,50" />
  <path class="sketch-path" d="M150,50 L130,30" />
  <path class="sketch-path" d="M120,70 L90,50" />
</svg>
"""

    # Computer/phone
    DEVICE = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <rect class="sketch-fill" x="100" y="80" width="200" height="140" rx="10" fill="#e0f2fe" />
  <rect class="sketch-fill" x="110" y="90" width="180" height="110" fill="#fff" />
  <rect class="sketch-fill" x="170" y="225" width="60" height="20" rx="3" />
  <rect class="sketch-fill" x="150" y="250" width="100" height="15" rx="3" />
  <circle class="sketch-fill" cx="200" cy="145" r="30" fill="#f0f9ff" />
  <path class="sketch-path" d="M185,140 L195,150 L215,130" />
</svg>
"""

    # Phone mobile
    PHONE = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <rect class="sketch-fill" x="150" y="50" width="100" height="200" rx="15" fill="#e0f2fe" />
  <rect class="sketch-fill" x="160" y="70" width="80" height="140" fill="#fff" />
  <circle class="sketch-fill" cx="200" cy="235" r="8" />
  <path class="sketch-path" d="M185,55 L215,55" />
  <rect class="sketch-fill" x="180" y="100" width="40" height="60" rx="5" fill="#f0f9ff" />
</svg>
"""

    # Arrows / flow
    FLOW_ARROWS = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <circle class="sketch-fill" cx="60" cy="150" r="30" />
  <path class="sketch-path" d="M90,150 L160,150 L150,140" />
  <path class="sketch-path" d="M160,150 L150,160" />
  <circle class="sketch-fill" cx="200" cy="150" r="30" />
  <path class="sketch-path" d="M230,150 L300,150 L290,140" />
  <path class="sketch-path" d="M300,150 L290,160" />
  <circle class="sketch-fill" cx="340" cy="150" r="30" />
</svg>
"""

    # Simple person
    PERSON = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <circle class="sketch-fill" cx="200" cy="80" r="40" />
  <path class="sketch-fill" d="M150,140 Q150,160 160,180 L160,260 L180,260 L180,200 Q200,210 220,200 L220,260 L240,260 L240,180 Q250,160 250,140 Z" fill="#e0e7ff" />
  <path class="sketch-path" d="M180,95 Q200,105 220,95" />
  <circle class="sketch-fill" cx="185" cy="80" r="4" fill="#333" />
  <circle class="sketch-fill" cx="215" cy="80" r="4" fill="#333" />
</svg>
"""

    # Speech bubble
    SPEECH_BUBBLE = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-fill" d="M80,80 Q80,50 110,50 L290,50 Q320,50 320,80 L320,180 Q320,210 290,210 L180,210 L140,250 L150,210 L110,210 Q80,210 80,180 Z" fill="#fffbeb" />
  <text x="200" y="130" text-anchor="middle" font-size="30" font-family="Caveat">...</text>
</svg>
"""

    # Question mark / confusion
    QUESTION_MARK = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-path" d="M200,80 Q250,80 250,120 Q250,150 200,150 Q180,150 180,170 L180,190" stroke-width="8" />
  <circle class="sketch-fill" cx="200" cy="220" r="10" />
  <path class="sketch-path" d="M150,100 Q130,140 150,180" />
  <path class="sketch-path" d="M250,100 Q270,140 250,180" />
</svg>
"""

    # Check mark / success
    CHECK_MARK = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <circle class="sketch-fill" cx="200" cy="150" r="80" fill="#d1fae5" />
  <path class="sketch-path" d="M150,150 L180,180 L260,100" stroke="#059669" stroke-width="12" />
</svg>
"""

    # Star / highlight
    STAR = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-fill" d="M200,50 L230,130 L310,130 L250,180 L270,260 L200,210 L130,260 L150,180 L90,130 L170,130 Z" fill="#fef3c7" />
</svg>
"""

    # Book / learning
    BOOK = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-fill" d="M100,100 L100,220 L200,250 L300,220 L300,100 L200,130 Z" fill="#fff" stroke="#333" stroke-width="4" />
  <path class="sketch-path" d="M100,100 L200,130 L200,250" />
  <path class="sketch-path" d="M300,100 L200,130" />
  <path class="sketch-path" d="M120,140 L180,150" />
  <path class="sketch-path" d="M120,160 L180,170" />
  <path class="sketch-path" d="M120,180 L180,190" />
  <path class="sketch-path" d="M220,150 L280,140" />
  <path class="sketch-path" d="M220,170 L280,160" />
  <path class="sketch-path" d="M220,190 L280,180" />
</svg>
"""

    # Chart / graph
    CHART = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <path class="sketch-path" d="M80,250 L80,50" />
  <path class="sketch-path" d="M80,250 L350,250" />
  <path class="sketch-path" d="M80,250 L140,180 L200,200 L280,100 L320,60" fill="none" stroke="#059669" stroke-width="4" />
  <circle class="sketch-fill" cx="140" cy="180" r="6" />
  <circle class="sketch-fill" cx="200" cy="200" r="6" />
  <circle class="sketch-fill" cx="280" cy="100" r="6" />
  <circle class="sketch-fill" cx="320" cy="60" r="6" />
</svg>
"""

    # Lock / security
    LOCK = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <rect class="sketch-fill" x="150" y="120" width="100" height="100" rx="10" fill="#fef3c7" />
  <path class="sketch-path" d="M170,120 L170,90 Q170,60 200,60 Q230,60 230,90 L230,120" />
  <circle class="sketch-fill" cx="200" cy="170" r="15" />
  <path class="sketch-path" d="M200,185 L200,200" />
</svg>
"""

    # Earth / globe
    GLOBE = """
<svg viewBox="0 0 400 300" class="sketch-svg">
  <circle class="sketch-fill" cx="200" cy="150" r="80" fill="#e0f2fe" />
  <path class="sketch-path" d="M120,150 Q200,120 280,150" />
  <path class="sketch-path" d="M120,150 Q200,180 280,150" />
  <path class="sketch-path" d="M200,70 L200,230" />
  <path class="sketch-path" d="M140,90 Q200,150 140,210" />
  <path class="sketch-path" d="M260,90 Q200,150 260,210" />
</svg>
"""

    # Mapping of concept keywords to SVG sketches
    SKETCH_MAP = {
        # Tech/Network
        "router": ROUTER_WAVES,
        "wifi": ROUTER_WAVES,
        "network": ROUTER_WAVES,
        "internet": ROUTER_WAVES,
        "connection": ROUTER_WAVES,
        "wireless": ROUTER_WAVES,
        "radio": ROUTER_WAVES,
        "signal": ROUTER_WAVES,
        
        # Thinking/Learning
        "brain": BRAIN_THOUGHT,
        "think": BRAIN_THOUGHT,
        "idea": LIGHT_BULB,
        "thought": BRAIN_THOUGHT,
        "learn": BRAIN_THOUGHT,
        "remember": BRAIN_THOUGHT,
        "understand": BRAIN_THOUGHT,
        
        # Innovation
        "invention": LIGHT_BULB,
        "discover": LIGHT_BULB,
        "create": LIGHT_BULB,
        "innovate": LIGHT_BULB,
        "lightbulb": LIGHT_BULB,
        
        # Devices
        "computer": DEVICE,
        "laptop": DEVICE,
        "phone": PHONE,
        "mobile": PHONE,
        "device": DEVICE,
        "smartphone": PHONE,
        
        # Flow/Process
        "flow": FLOW_ARROWS,
        "process": FLOW_ARROWS,
        "step": FLOW_ARROWS,
        "sequence": FLOW_ARROWS,
        "arrows": FLOW_ARROWS,
        
        # People
        "person": PERSON,
        "people": PERSON,
        "human": PERSON,
        "you": PERSON,
        "we": PERSON,
        
        # Communication
        "speak": SPEECH_BUBBLE,
        "talk": SPEECH_BUBBLE,
        "say": SPEECH_BUBBLE,
        "message": SPEECH_BUBBLE,
        "bubble": SPEECH_BUBBLE,
        
        # Questions
        "question": QUESTION_MARK,
        "why": QUESTION_MARK,
        "how": QUESTION_MARK,
        "what": QUESTION_MARK,
        "confuse": QUESTION_MARK,
        "puzzle": QUESTION_MARK,
        
        # Success
        "success": CHECK_MARK,
        "done": CHECK_MARK,
        "complete": CHECK_MARK,
        "finish": CHECK_MARK,
        "check": CHECK_MARK,
        
        # Highlight
        "star": STAR,
        "highlight": STAR,
        "important": STAR,
        "key": STAR,
        "main": STAR,
        
        # Learning/Reading
        "book": BOOK,
        "read": BOOK,
        "study": BOOK,
        "education": BOOK,
        "knowledge": BOOK,
        
        # Data/Analytics
        "chart": CHART,
        "graph": CHART,
        "data": CHART,
        "growth": CHART,
        "trend": CHART,
        
        # Security
        "secure": LOCK,
        "safety": LOCK,
        "protect": LOCK,
        "lock": LOCK,
        "privacy": LOCK,
        
        # Global
        "world": GLOBE,
        "global": GLOBE,
        "earth": GLOBE,
        "planet": GLOBE,
        "international": GLOBE,
    }
    
    @classmethod
    def get_sketch(cls, description: str, fallback: str = None) -> str:
        """Get an SVG sketch based on a description or keyword.
        
        Args:
            description: Text description of what to draw
            fallback: Fallback sketch to use if no match found
            
        Returns:
            SVG string
        """
        description_lower = description.lower()
        
        # Check for keyword matches
        for keyword, svg in cls.SKETCH_MAP.items():
            if keyword in description_lower:
                return svg
        
        # If no match, return fallback or random
        if fallback:
            return cls.SKETCH_MAP.get(fallback, cls.QUESTION_MARK)
        
        # Return random sketch as fallback
        return random.choice(list(cls.SKETCH_MAP.values()))
    
    @classmethod
    def list_available_sketches(cls) -> list[str]:
        """List all available sketch names."""
        return list(cls.SKETCH_MAP.keys())
    
    @classmethod
    def get_all_sketches(cls) -> dict:
        """Get all sketches as a dictionary."""
        return cls.SKETCH_MAP.copy()
