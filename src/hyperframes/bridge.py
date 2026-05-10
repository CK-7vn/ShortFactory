"""Bridge between ShortFactory brain and HyperFrames rendering."""

import json
import logging
import subprocess
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict

from .templates import get_template
from .svg_library import SVGLibrary

logger = logging.getLogger("shortfactory.hyperframes")


@dataclass
class SceneConfig:
    """Configuration for a single scene in a HyperFrames composition."""
    hook: str = ""
    heading: str = ""
    body: str = ""
    svg: str = ""
    start_time: float = 0.0
    duration: float = 10.0
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class CompositionConfig:
    """Configuration for a full HyperFrames composition."""
    template: str = "educational_sketch"
    scenes: List[SceneConfig] = field(default_factory=list)
    width: int = 1080
    height: int = 1920
    total_duration: float = 60.0
    
    def to_dict(self) -> dict:
        return {
            "template": self.template,
            "width": self.width,
            "height": self.height,
            "total_duration": self.total_duration,
            "scenes": [scene.to_dict() for scene in self.scenes]
        }


class HyperFramesBridge:
    """Bridge between ShortFactory brain and HyperFrames rendering."""
    
    def __init__(self, config: dict):
        """Initialize the HyperFrames bridge.
        
        Args:
            config: Configuration dictionary containing:
                - compositions_dir: Path to HyperFrames compositions directory
                - output_dir: Path for rendered videos
        """
        self.config = config
        self.compositions_dir = Path(config.get("compositions_dir", "./compositions"))
        self.output_dir = Path(config.get("output_dir", "./output"))
        self.compositions_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Load template settings
        self.template_config = get_template("educational_sketch")
        
        logger.info(f"HyperFrames bridge initialized")
        logger.info(f"  Compositions dir: {self.compositions_dir}")
        logger.info(f"  Output dir: {self.output_dir}")
    
    def render_from_plan(self, plan, output_path: str) -> str:
        """Take a ContentPlan and render via HyperFrames.
        
        Args:
            plan: ContentPlan object from the brain
            output_path: Output path for the rendered video
            
        Returns:
            Path to the rendered MP4 file
        """
        logger.info(f"Rendering from plan: {plan.title_suggestion}")
        
        # Generate scene data from plan
        scenes = self._plan_to_scenes(plan)
        
        # Generate HTML composition
        composition_path = self.generate_composition(
            scenes, 
            template="educational_sketch",
            title=plan.title_suggestion
        )
        
        # Render the composition
        result = self.render(composition_path, output_path)
        
        return result
    
    def _plan_to_scenes(self, plan) -> List[SceneConfig]:
        """Convert a ContentPlan to scene configurations.
        
        Args:
            plan: ContentPlan object
            
        Returns:
            List of SceneConfig objects
        """
        scenes = []
        
        # Scene 1: Hook
        if plan.hook_text:
            scenes.append(SceneConfig(
                hook=plan.hook_text,
                heading="",
                body="",
                svg=SVGLibrary.get_sketch(plan.hook_text, "question"),
                start_time=0.0,
                duration=7.0
            ))
        
        # Scene 2: Main explanation (break into multiple scenes if long)
        if plan.commentary:
            # Simple heuristic: split into 2-3 scenes
            words = plan.commentary.split()
            words_per_scene = len(words) // 2
            
            for i in range(2):
                start = i * words_per_scene
                end = start + words_per_scene if i == 0 else len(words)
                scene_text = " ".join(words[start:end])
                
                scenes.append(SceneConfig(
                    hook="",
                    heading=plan.title_suggestion if i == 0 else "",
                    body=scene_text,
                    svg=SVGLibrary.get_sketch(scene_text, "brain"),
                    start_time=7.0 + (i * 15.0),
                    duration=15.0
                ))
        
        # Scene 3: CTA
        scenes.append(SceneConfig(
            hook="",
            heading="Want More?",
            body="Follow for more!",
            svg=SVGLibrary.CHECK_MARK,
            start_time=52.0,
            duration=8.0
        ))
        
        return scenes
    
    def generate_composition(self, scenes: List[SceneConfig], 
                            template: str = "educational_sketch",
                            title: str = "composition") -> str:
        """Generate an HTML composition file from scene data.
        
        Args:
            scenes: List of SceneConfig objects
            template: Template name to use
            title: Title for the composition file
            
        Returns:
            Path to the generated HTML file
        """
        # Load template HTML
        template_path = self.compositions_dir / f"{template}.html"
        
        if not template_path.exists():
            raise FileNotFoundError(f"Template not found: {template_path}")
        
        with open(template_path, 'r') as f:
            html_content = f.read()
        
        # Create composition config
        composition = CompositionConfig(
            template=template,
            scenes=scenes,
            width=self.template_config["width"],
            height=self.template_config["height"],
            total_duration=sum(s.duration for s in scenes)
        )
        
        # Inject scene data as JSON into data-scenes attribute
        import re
        scenes_json = json.dumps([s.to_dict() for s in scenes], ensure_ascii=False)
        # Replace the placeholder data-scenes='' with actual scene data
        html_content = re.sub(
            r"data-scenes=['\"]?[^'\"]*['\"]?",
            "data-scenes='" + scenes_json.replace("'", "&#39;") + "'",
            html_content,
            count=1
        )
        
        # Write composition file
        timestamp = self._get_timestamp()
        composition_name = f"{title}_{timestamp}.html"
        composition_path = self.compositions_dir / composition_name
        
        with open(composition_path, 'w') as f:
            f.write(html_content)
        
        logger.info(f"Generated composition: {composition_path}")
        return str(composition_path)
    
    def generate_svg_sketch(self, description: str) -> str:
        """Generate an SVG sketch from a text description.
        
        For now, uses a library of pre-built SVG components.
        Eventually this will call Claude Code or an LLM.
        
        Args:
            description: Text description of what to draw
            
        Returns:
            SVG string
        """
        return SVGLibrary.get_sketch(description)
    
    def render(self, composition_path: str, output_path: str,
               fps: int = 30, quality: str = "high") -> str:
        """Execute HyperFrames render CLI.
        
        Args:
            composition_path: Path to the HTML composition file
            output_path: Output path for the MP4 file
            fps: Frames per second
            quality: Quality setting (low, medium, high)
            
        Returns:
            Path to the rendered MP4 file
        """
        logger.info(f"Rendering composition: {composition_path}")
        
        # Ensure output path has .mp4 extension
        output_path = Path(output_path)
        if output_path.suffix != '.mp4':
            output_path = output_path.with_suffix('.mp4')
        
        output_path = str(output_path.resolve())
        
        # Determine project dir and composition name
        # HyperFrames render takes a project dir as arg, -c for the composition file
        composition_path = Path(composition_path).resolve()
        project_dir = str(self.compositions_dir.resolve())
        
        # Get just the filename for -c flag
        comp_name = composition_path.name
        
        # Build npx hyperframes render command
        cmd = [
            "npx", "hyperframes", "render",
            project_dir,
            "-c", comp_name,
            "-o", output_path,
            "-f", str(fps),
            "-q", quality,
        ]
        
        logger.info(f"Running: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.compositions_dir),
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode != 0:
                logger.error(f"HyperFrames render failed:")
                logger.error(f"  stdout: {result.stdout}")
                logger.error(f"  stderr: {result.stderr}")
                raise RuntimeError(f"Render failed: {result.stderr}")
            
            logger.info(f"✅ Render successful: {output_path}")
            return output_path
            
        except subprocess.TimeoutExpired:
            logger.error("Render timed out after 5 minutes")
            raise RuntimeError("Render timed out")
        except FileNotFoundError:
            logger.error("npx or hyperframes not found")
            raise RuntimeError("HyperFrames CLI not installed")
    
    def _get_timestamp(self) -> str:
        """Get a timestamp string for filenames."""
        from datetime import datetime
        return datetime.now().strftime("%Y%m%d_%H%M%S")
    
    def quick_render(self, scenes_data: List[Dict[str, Any]], 
                     output_name: str = "output") -> str:
        """Quick render from scene data dict.
        
        Args:
            scenes_data: List of scene dictionaries
            output_name: Name for the output file (without extension)
            
        Returns:
            Path to the rendered MP4 file
        """
        # Convert dicts to SceneConfig objects
        scenes = [SceneConfig(**scene) for scene in scenes_data]
        
        # Generate composition
        composition_path = self.generate_composition(scenes, title=output_name)
        
        # Render
        output_path = str(self.output_dir / f"{output_name}.mp4")
        return self.render(composition_path, output_path)
