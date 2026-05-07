"""FL Studio project file (.flp) builder using pyflp."""

import logging
from pathlib import Path

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject
from beatforge.exceptions import AssemblyError

logger = logging.getLogger(__name__)


class FLPBuilder(PipelineStep):
    """Build FL Studio .flp project files."""

    name = "assembly"

    def __init__(self, template_path: Path | None = None, gpu_manager=None):
        super().__init__(gpu_manager)
        self.template_path = template_path

    def validate_input(self, project: BeatForgeProject) -> bool:
        if not project.stems and not project.generated_elements:
            logger.error("No stems or generated elements to assemble")
            return False
        return True

    def execute(self, project: BeatForgeProject) -> Path:
        """Build FLP file and organize output directory."""
        from beatforge.assemblers.file_organizer import FileOrganizer
        from beatforge.assemblers.template_manager import TemplateManager

        # Organize files first
        organizer = FileOrganizer()
        organizer.organize(project)
        self._set_progress(0.3)

        # Try pyflp-based FLP generation
        try:
            flp_path = self._build_flp(project)
            self._set_progress(1.0)
            return flp_path
        except Exception as e:
            logger.warning(f"pyflp FLP generation failed: {e}")
            logger.info("Falling back to organized file output")
            self._set_progress(1.0)
            return project.output_dir

    def _build_flp(self, project: BeatForgeProject) -> Path:
        """Build FLP using pyflp."""
        try:
            import pyflp
        except ImportError:
            raise AssemblyError("pyflp not installed. Install with: pip install pyflp")

        output_path = project.output_dir / f"{project.name}.flp"

        if self.template_path and self.template_path.exists():
            logger.info(f"Loading template: {self.template_path}")
            flp = pyflp.parse(str(self.template_path))
        else:
            logger.info("Creating new FLP project")
            # pyflp doesn't support creating from scratch easily
            # We'll use a minimal approach
            raise AssemblyError("Template-based FLP creation requires a template file")

        # Set tempo
        if project.bpm > 0:
            flp.tempo = int(project.bpm)

        # Add stem audio files
        for i, stem in enumerate(project.stems):
            try:
                # Add channel with audio file
                channel = flp.channels.add(
                    name=stem.name,
                    color=0x00FF00,  # Green for original stems
                )
                channel.sample_path = str(stem.audio_track.file_path)
                logger.info(f"Added stem to FLP: {stem.name}")
            except Exception as e:
                logger.warning(f"Failed to add stem {stem.name}: {e}")

        # Add generated elements
        for elem in project.generated_elements:
            if elem.audio_path and elem.audio_path.exists():
                try:
                    name = elem.metadata.get("type", "generated")
                    channel = flp.channels.add(
                        name=f"AI_{name}",
                        color=0xFF6600,  # Orange for AI-generated
                    )
                    channel.sample_path = str(elem.audio_path)
                    logger.info(f"Added generated element: {name}")
                except Exception as e:
                    logger.warning(f"Failed to add generated element: {e}")

        # Save
        pyflp.save(flp, str(output_path))
        logger.info(f"FLP saved: {output_path}")
        return output_path

    def build_from_files(self, project: BeatForgeProject) -> Path:
        """Alternative: build a minimal FLP by listing files in a text manifest."""
        manifest_path = project.output_dir / "project_manifest.txt"

        lines = [
            f"# BeatForge Project: {project.name}",
            f"# BPM: {project.bpm}",
            f"# Key: {project.key}",
            "",
            "== STEMS ==",
        ]

        for stem in project.stems:
            lines.append(f"  {stem.name}: {stem.audio_track.file_path}")

        lines.append("")
        lines.append("== MIDI ==")
        for clip in project.midi_clips:
            lines.append(f"  {clip.instrument_type}: {clip.file_path}")

        lines.append("")
        lines.append("== AI GENERATED ==")
        for elem in project.generated_elements:
            if elem.audio_path:
                lines.append(f"  {elem.metadata.get('type', 'unknown')}: {elem.audio_path}")

        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        logger.info(f"Project manifest saved: {manifest_path}")
        return manifest_path
