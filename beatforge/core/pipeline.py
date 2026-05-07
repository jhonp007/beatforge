"""Pipeline engine — orchestrates the full production workflow."""

from __future__ import annotations
import logging
from typing import Any, Callable

from beatforge.models.project_state import BeatForgeProject
from beatforge.core.pipeline_step import PipelineStep
from beatforge.core.gpu_manager import GPUManager

logger = logging.getLogger(__name__)


class PipelineEngine:
    """Orchestrates all steps: separation → analysis → extraction → generation → assembly."""

    STEPS = [
        "separation",
        "analysis",
        "spectral",
        "extraction",
        "generation",
        "assembly",
    ]

    def __init__(self, project: BeatForgeProject, config=None):
        self.project = project
        self.config = config
        self.gpu_manager = GPUManager()
        self._steps: dict[str, PipelineStep] = {}
        self._progress_callback: Callable[[str, float], None] | None = None

    def register_step(self, name: str, step: PipelineStep):
        """Register a pipeline step implementation."""
        self._steps[name] = step

    def on_progress(self, callback: Callable[[str, float], None]):
        """Set progress callback: callback(step_name, progress_0_to_1)."""
        self._progress_callback = callback

    def run(self, start_step: str | None = None, end_step: str | None = None):
        """Execute pipeline from start_step to end_step (inclusive)."""
        steps = self._get_step_range(start_step, end_step)
        logger.info(f"Running pipeline: {' → '.join(steps)}")

        for step_name in steps:
            step = self._steps.get(step_name)
            if step is None:
                logger.warning(f"Step '{step_name}' not registered, skipping")
                continue

            logger.info(f"Executing step: {step_name}")
            if not step.validate_input(self.project):
                logger.error(f"Step '{step_name}' validation failed")
                raise RuntimeError(f"Pipeline step '{step_name}' validation failed")

            result = step.execute(self.project)
            self._store_result(step_name, result)
            self.project.update_modified()

            if self._progress_callback:
                self._progress_callback(step_name, 1.0)

            logger.info(f"Step '{step_name}' completed")

    def run_step(self, step_name: str) -> Any:
        """Run a single step."""
        step = self._steps.get(step_name)
        if step is None:
            raise ValueError(f"Step '{step_name}' not registered")
        result = step.execute(self.project)
        self._store_result(step_name, result)
        self.project.update_modified()
        return result

    def _get_step_range(self, start: str | None, end: str | None) -> list[str]:
        all_steps = self.STEPS
        if start:
            idx_start = all_steps.index(start)
        else:
            idx_start = 0
        if end:
            idx_end = all_steps.index(end) + 1
        else:
            idx_end = len(all_steps)
        return all_steps[idx_start:idx_end]

    def _store_result(self, step_name: str, result: Any):
        """Store step result in the project."""
        if result is None:
            return
        if step_name == "separation":
            self.project.stems = result
        elif step_name == "analysis":
            if isinstance(result, dict):
                self.project.analysis.update(result)
                # Update project-level BPM/key from the main analysis
                for track_id, analysis in result.items():
                    if analysis.bpm > 0:
                        self.project.bpm = analysis.bpm
                    if analysis.key:
                        self.project.key = analysis.key
                    break
        elif step_name == "extraction":
            self.project.midi_clips = result
        elif step_name == "generation":
            if isinstance(result, list):
                self.project.generated_elements.extend(result)
            else:
                self.project.generated_elements.append(result)
        elif step_name == "assembly":
            pass  # FLP file already written to disk
