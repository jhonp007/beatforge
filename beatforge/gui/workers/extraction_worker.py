"""Worker thread for MIDI extraction."""

from beatforge.gui.workers.base_worker import BaseWorker
from beatforge.extractors.midi_extractor import MidiExtractor
from beatforge.models.project_state import BeatForgeProject


class ExtractionWorker(BaseWorker):
    """Run MIDI extraction in background."""

    def __init__(self, project: BeatForgeProject, parent=None):
        super().__init__(parent)
        self.project = project

    def run(self):
        try:
            extractor = MidiExtractor()
            clips = extractor.execute(self.project)
            self.finished.emit(clips)
        except Exception as e:
            self.error.emit(str(e))
