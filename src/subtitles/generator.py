"""Subtitle generator — Whisper transcription → styled ASS/SRT subtitles."""

import json
import logging
import math
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger("shortfactory.subtitles")


@dataclass
class SubtitleWord:
    """A single word with timing."""
    word: str
    start: float
    end: float
    confidence: float = 1.0
    
    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class SubtitleSegment:
    """A subtitle segment (sentence or phrase)."""
    words: list[SubtitleWord]
    text: str = ""
    
    def __post_init__(self):
        if not self.text and self.words:
            self.text = " ".join(w.word for w in self.words)
    
    @property
    def start(self) -> float:
        return self.words[0].start if self.words else 0.0
    
    @property
    def end(self) -> float:
        return self.words[-1].end if self.words else 0.0
    
    @property
    def duration(self) -> float:
        return self.end - self.start


class WhisperTranscriber:
    """Transcribe audio/video using Whisper."""
    
    def __init__(self, model_size: str = "base"):
        self.model_size = model_size
        self._model = None
    
    def _get_model(self):
        """Lazy-load Whisper model."""
        if self._model is not None:
            return self._model
        
        try:
            from faster_whisper import WhisperModel
            logger.info(f"Loading faster-whisper model: {self.model_size}")
            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            return self._model
        except ImportError:
            pass
        
        try:
            import whisper
            logger.info(f"Loading whisper model: {self.model_size}")
            self._model = whisper.load_model(self.model_size)
            return self._model
        except ImportError:
            raise RuntimeError(
                "No Whisper available. Install with: pip install openai-whisper OR pip install faster-whisper"
            )
    
    def transcribe(self, filepath: str, word_timestamps: bool = True) -> list[SubtitleSegment]:
        """Transcribe audio/video file."""
        model = self._get_model()
        segments = []
        
        # faster-whisper path
        if hasattr(model, 'transcribe') and 'faster_whisper' in str(type(model).__module__):
            segs, info = model.transcribe(
                filepath,
                word_timestamps=word_timestamps,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=300),
            )
            for seg in segs:
                words = []
                if seg.words:
                    for w in seg.words:
                        words.append(SubtitleWord(
                            word=w.word.strip(),
                            start=w.start,
                            end=w.end,
                        ))
                if words:
                    segments.append(SubtitleSegment(words=words))
        
        # openai-whisper path
        else:
            result = model.transcribe(filepath, word_timestamps=word_timestamps)
            for seg in result.get("segments", []):
                words = []
                for w in seg.get("words", []):
                    words.append(SubtitleWord(
                        word=w["word"].strip(),
                        start=w["start"],
                        end=w["end"],
                    ))
                if not words:
                    words = [SubtitleWord(
                        word=seg["text"].strip(),
                        start=seg["start"],
                        end=seg["end"],
                    )]
                segments.append(SubtitleSegment(words=words))
        
        logger.info(f"Transcribed {len(segments)} segments from {filepath}")
        return segments


class ASSSubtitleGenerator:
    """Generate styled ASS (Advanced SubStation Alpha) subtitles."""
    
    # ASS color format: &HAABBGGRR (alpha + blue + green + red, reversed from hex)
    STYLES = {
        "word_by_word": {
            "description": "Each word appears and highlights one at a time",
            "effects": True,
        },
        "karaoke": {
            "description": "Smooth color sweep across words",
            "effects": True,
        },
        "bold_highlight": {
            "description": "Current word is bold and colored, rest are white",
            "effects": True,
        },
        "classic": {
            "description": "Standard subtitle display, no word animation",
            "effects": False,
        },
    }
    
    def __init__(self, config: dict):
        sub_config = config.get("subtitles", {})
        self.style_name = sub_config.get("style", "word_by_word")
        self.font = sub_config.get("font", "Montserrat-Bold")
        self.font_size = sub_config.get("font_size", 52)
        self.primary_color = self._hex_to_ass(sub_config.get("primary_color", "&H00FFFFFF"))
        self.outline_color = self._hex_to_ass(sub_config.get("outline_color", "&H00000000"))
        self.shadow_color = self._hex_to_ass(sub_config.get("shadow_color", "&H80000000"))
        self.highlight_color = self._hex_to_ass(sub_config.get("highlight_color", "&H00FFFF00"))
        self.outline_width = sub_config.get("outline_width", 3)
        self.shadow_offset = sub_config.get("shadow_offset", 2)
        self.position = sub_config.get("position", "bottom")
        self.margin_v = sub_config.get("margin_v", 80)
        self.background_enabled = sub_config.get("background_enabled", True)
        self.background_color = sub_config.get("background_color", "&H60000000")
        self.background_padding = sub_config.get("background_padding", 8)
        self.video_width = config.get("video", {}).get("width", 1080)
        self.video_height = config.get("video", {}).get("height", 1920)
    
    def _hex_to_ass(self, color: str) -> str:
        """Convert color string to ASS format if needed."""
        if color.startswith("&H"):
            return color
        # Handle #RRGGBB format
        if color.startswith("#"):
            r, g, b = color[1:3], color[3:5], color[5:7]
            return f"&H00{b}{g}{r}"
        return color
    
    def _get_position_override(self) -> str:
        """Get position override text for subtitles."""
        cx = self.video_width // 2
        if self.position == "top":
            y = self.margin_v
        elif self.position == "center":
            y = self.video_height // 2
        else:  # bottom
            y = self.video_height - self.margin_v
        return f"\\an8\\pos({cx},{y})"
    
    def _get_background_text(self, text: str) -> str:
        """Add background box behind text."""
        if not self.background_enabled:
            return text
        # ASS background using \4a (alpha) and \4c (color)
        return text
    
    def generate(self, segments: list[SubtitleSegment], output_path: str) -> str:
        """Generate ASS subtitle file."""
        lines = self._generate_header()
        
        style_info = self.STYLES.get(self.style_name, self.STYLES["word_by_word"])
        
        if self.style_name == "classic" or not style_info["effects"]:
            lines.extend(self._generate_classic(segments))
        elif self.style_name == "word_by_word":
            lines.extend(self._generate_word_by_word(segments))
        elif self.style_name == "karaoke":
            lines.extend(self._generate_karaoke(segments))
        elif self.style_name == "bold_highlight":
            lines.extend(self._generate_bold_highlight(segments))
        else:
            lines.extend(self._generate_word_by_word(segments))
        
        content = "\n".join(lines)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8-sig") as f:
            f.write(content)
        
        logger.info(f"Generated ASS subtitles: {output_path}")
        return output_path
    
    def _generate_header(self) -> list[str]:
        """Generate ASS file header."""
        return [
            "[Script Info]",
            "Title: ShortFactory Generated Subtitles",
            "ScriptType: v4.00+",
            f"PlayResX: {self.video_width}",
            f"PlayResY: {self.video_height}",
            "WrapStyle: 0",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Default,{self.font},{self.font_size},"
            f"{self.primary_color},{self.highlight_color},"
            f"{self.outline_color},{self.shadow_color},"
            f"0,0,0,0,100,100,0,0,1,"
            f"{self.outline_width},{self.shadow_offset},"
            f"2,10,10,{self.margin_v},1",
            f"Style: Highlight,{self.font},{self.font_size},"
            f"{self.highlight_color},{self.highlight_color},"
            f"{self.outline_color},{self.shadow_color},"
            f"-1,0,0,0,100,100,2,0,1,"
            f"{self.outline_width + 1},{self.shadow_offset},"
            f"2,10,10,{self.margin_v},1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    
    def _ass_timestamp(self, seconds: float) -> str:
        """Format seconds to ASS timestamp."""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int((seconds % 1) * 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
    
    def _dialogue_line(self, start: float, end: float, style: str, text: str) -> str:
        """Generate a single ASS dialogue line."""
        pos = self._get_position_override()
        return f"Dialogue: 0,{self._ass_timestamp(start)},{self._ass_timestamp(end)},{style},,0,0,0,,{pos}{text}"
    
    def _generate_classic(self, segments: list[SubtitleSegment]) -> list[str]:
        """Generate classic (no animation) subtitles."""
        lines = []
        for seg in segments:
            if not seg.words:
                continue
            text = seg.text
            if self.background_enabled:
                text = f"{{\\4a&H60&\\4c{self._hex_to_ass(self.background_color)}}}{text}"
            lines.append(self._dialogue_line(seg.start, seg.end, "Default", text))
        return lines
    
    def _generate_word_by_word(self, segments: list[SubtitleSegment]) -> list[str]:
        """Generate word-by-word pop-in subtitles."""
        lines = []
        for seg in segments:
            if not seg.words:
                continue
            
            # Show the full sentence with upcoming words dimmed
            for i, word in enumerate(seg.words):
                # Words before current: shown normally
                before = " ".join(w.word for w in seg.words[:i])
                # Current word: highlighted
                current = word.word
                # Words after current: dimmed
                after = " ".join(w.word for w in seg.words[i+1:])
                
                # Build the display text
                parts = []
                if before:
                    parts.append(before)
                parts.append(f"{{\\rHighlight}}{current}{{\\rDefault}}")
                if after:
                    parts.append(after)
                
                text = " ".join(parts)
                if self.background_enabled:
                    text = f"{{\\4a&H60&\\4c&H000000&}}{text}"
                
                # Pop animation: slight scale-up on the highlighted word
                lines.append(self._dialogue_line(word.start, word.end, "Default", text))
        
        return lines
    
    def _generate_karaoke(self, segments: list[SubtitleSegment]) -> list[str]:
        """Generate karaoke-style color sweep subtitles."""
        lines = []
        for seg in segments:
            if not seg.words:
                continue
            
            full_text = seg.text
            # Use \k (karaoke) tags for smooth color sweep
            karaoke_parts = []
            for word in seg.words:
                dur_cs = max(1, int(word.duration * 100))  # duration in centiseconds
                karaoke_parts.append(f"{{\\k{dur_cs}}}{word.word}")
            
            text = "".join(karaoke_parts)
            lines.append(self._dialogue_line(seg.start, seg.end, "Default", text))
        
        return lines
    
    def _generate_bold_highlight(self, segments: list[SubtitleSegment]) -> list[str]:
        """Generate bold-highlight style (current word bold + colored)."""
        lines = []
        for seg in segments:
            if not seg.words:
                continue
            
            for i, word in enumerate(seg.words):
                parts = []
                
                for j, w in enumerate(seg.words):
                    if j < i:
                        parts.append(w.word)
                    elif j == i:
                        parts.append(f"{{\\rHighlight\\b1}}{w.word}{{\\rDefault\\b0}}")
                    else:
                        # Future words slightly transparent
                        parts.append(f"{{\\1a&H80&}}{w.word}{{\\1a&H00&}}")
                
                text = " ".join(parts)
                lines.append(self._dialogue_line(word.start, word.end, "Default", text))
        
        return lines


class SRTSubtitleGenerator:
    """Generate simple SRT subtitle files."""
    
    def generate(self, segments: list[SubtitleSegment], output_path: str) -> str:
        """Generate SRT subtitle file."""
        lines = []
        
        for i, seg in enumerate(segments, 1):
            if not seg.words:
                continue
            
            start_srt = self._srt_timestamp(seg.start)
            end_srt = self._srt_timestamp(seg.end)
            
            lines.append(str(i))
            lines.append(f"{start_srt} --> {end_srt}")
            lines.append(seg.text)
            lines.append("")
        
        content = "\n".join(lines)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        
        logger.info(f"Generated SRT subtitles: {output_path}")
        return output_path
    
    def _srt_timestamp(self, seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


class SubtitleGenerator:
    """Main subtitle generator — orchestrates transcription and subtitle creation."""
    
    def __init__(self, config: dict):
        self.config = config
        self.transcriber = WhisperTranscriber(model_size="base")
        self.ass_gen = ASSSubtitleGenerator(config)
        self.srt_gen = SRTSubtitleGenerator()
    
    def generate_from_file(self, filepath: str, output_dir: str, 
                          formats: list[str] = None) -> dict:
        """Generate subtitles from a video/audio file."""
        formats = formats or ["ass", "srt"]
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        stem = Path(filepath).stem
        
        # Transcribe
        logger.info(f"Transcribing: {filepath}")
        segments = self.transcriber.transcribe(filepath)
        
        if not segments:
            logger.warning(f"No speech detected in {filepath}")
            return {"segments": 0, "files": []}
        
        # Generate subtitle files
        files = {}
        if "ass" in formats:
            ass_path = str(output_dir / f"{stem}.ass")
            self.ass_gen.generate(segments, ass_path)
            files["ass"] = ass_path
        
        if "srt" in formats:
            srt_path = str(output_dir / f"{stem}.srt")
            self.srt_gen.generate(segments, srt_path)
            files["srt"] = srt_path
        
        # Save raw transcript
        transcript_path = str(output_dir / f"{stem}.json")
        with open(transcript_path, "w") as f:
            json.dump({
                "source": filepath,
                "segments": [
                    {
                        "text": seg.text,
                        "start": seg.start,
                        "end": seg.end,
                        "words": [
                            {"word": w.word, "start": w.start, "end": w.end}
                            for w in seg.words
                        ]
                    }
                    for seg in segments
                ]
            }, f, indent=2)
        files["transcript"] = transcript_path
        
        return {
            "segments": len(segments),
            "files": files,
        }
    
    def generate_from_segments(self, segments: list[SubtitleSegment], 
                               output_path: str, format: str = "ass") -> str:
        """Generate subtitle file from pre-existing segments."""
        if format == "srt":
            return self.srt_gen.generate(segments, output_path)
        return self.ass_gen.generate(segments, output_path)
