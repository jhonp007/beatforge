"""Worker thread for AI generation."""

from beatforge.gui.workers.base_worker import BaseWorker
from beatforge.generators.musicgen_generator import MusicGenGenerator
from beatforge.models.project_state import BeatForgeProject


class GenerationWorker(BaseWorker):
    """Run AI music generation in background."""

    def __init__(self, project: BeatForgeProject, config=None, parent=None):
        super().__init__(parent)
        self.project = project
        self.config = config

    def run(self):
        try:
            generator = MusicGenGenerator(
                model_size=self.config.musicgen_model_size if self.config else "large",
                default_duration=self.config.musicgen_default_duration if self.config else 8.0,
            )
            results = generator.execute(self.project)
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))
