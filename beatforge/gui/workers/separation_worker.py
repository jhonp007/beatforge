"""Worker thread for stem separation."""

from pathlib import Path

from beatforge.gui.workers.base_worker import BaseWorker
from beatforge.analyzers.stem_separator import StemSeparator
from beatforge.models.project_state import BeatForgeProject


class SeparationWorker(BaseWorker):
    """Run Demucs stem separation in background."""

    def __init__(self, project: BeatForgeProject, config=None, parent=None):
        super().__init__(parent)
        self.project = project
        self.config = config

    def run(self):
        try:
            separator = StemSeparator(
                model_name=self.config.demucs_model if self.config else "htdemucs_6s",
                device=self.config.demucs_device if self.config else "auto",
            )

            def on_progress(step, prog):
                self.progress.emit("separation", prog)

            separator._set_progress = on_progress
            stems = separator.execute(self.project)
            self.finished.emit(stems)
        except Exception as e:
            self.error.emit(str(e))
