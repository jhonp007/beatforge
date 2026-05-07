"""Output file organization."""

import logging
import shutil
from pathlib import Path

from beatforge.models.project_state import BeatForgeProject

logger = logging.getLogger(__name__)


class FileOrganizer:
    """Organize output files into a clean directory structure."""

    def organize(self, project: BeatForgeProject):
        """Create organized output directory structure."""
        base = project.output_dir

        # Create subdirectories
        (base / "stems").mkdir(parents=True, exist_ok=True)
        (base / "midi").mkdir(parents=True, exist_ok=True)
        (base / "generated").mkdir(parents=True, exist_ok=True)
        (base / "analysis").mkdir(parents=True, exist_ok=True)

        # Copy stems to stems/ directory if not already there
        for stem in project.stems:
            src = stem.audio_track.file_path
            dst = base / "stems" / src.name
            if src.exists() and not dst.exists():
                shutil.copy2(str(src), str(dst))
                logger.info(f"Copied stem: {dst}")

        # Copy MIDI files
        for clip in project.midi_clips:
            src = clip.file_path
            if src.exists():
                dst = base / "midi" / src.name
                if not dst.exists():
                    shutil.copy2(str(src), str(dst))

        # Save analysis results as JSON
        if project.analysis:
            import json
            analysis_data = {}
            for track_id, result in project.analysis.items():
                analysis_data[track_id] = result.to_dict()

            analysis_path = base / "analysis" / "analysis.json"
            with open(analysis_path, "w", encoding="utf-8") as f:
                json.dump(analysis_data, f, indent=2, ensure_ascii=False)
            logger.info(f"Saved analysis: {analysis_path}")

        # Save project metadata
        self._save_project_metadata(project)

    def _save_project_metadata(self, project: BeatForgeProject):
        """Save project metadata as JSON."""
        import json
        from dataclasses import asdict

        metadata = {
            "name": project.name,
            "bpm": project.bpm,
            "key": project.key,
            "stems": [
                {"name": s.name, "file": str(s.audio_track.file_path)}
                for s in project.stems
            ],
            "midi_clips": [
                {"type": c.instrument_type, "file": str(c.file_path)}
                for c in project.midi_clips
            ],
            "generated": [
                {"type": g.metadata.get("type", ""), "file": str(g.audio_path)}
                for g in project.generated_elements
                if g.audio_path
            ],
        }

        path = project.output_dir / "project.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved project metadata: {path}")
