"""Worker thread for audio analysis."""

from beatforge.gui.workers.base_worker import BaseWorker
from beatforge.analyzers.audio_analyzer import AudioAnalyzer
from beatforge.analyzers.spectral_analyzer import SpectralAnalyzer
from beatforge.analyzers.chord_analyzer import ChordAnalyzer
from beatforge.models.project_state import BeatForgeProject


class AnalysisWorker(BaseWorker):
    """Run audio analysis in background."""

    def __init__(self, project: BeatForgeProject, parent=None):
        super().__init__(parent)
        self.project = project

    def run(self):
        try:
            results = {}

            # Audio analysis (BPM, key)
            self.progress.emit("analysis", 0.0)
            audio_analyzer = AudioAnalyzer()
            audio_results = audio_analyzer.execute(self.project)
            results["audio"] = audio_results
            self.progress.emit("analysis", 0.5)

            # Spectral analysis
            spectral_analyzer = SpectralAnalyzer()
            spectral_results = spectral_analyzer.execute(self.project)
            results["spectral"] = spectral_results
            self.progress.emit("analysis", 0.8)

            # Chord analysis
            chord_analyzer = ChordAnalyzer()
            chord_results = chord_analyzer.execute(self.project)
            results["chords"] = chord_results
            self.progress.emit("analysis", 1.0)

            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))
