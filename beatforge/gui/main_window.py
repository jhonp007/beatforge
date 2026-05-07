"""Main application window."""

import logging
from pathlib import Path

try:
    from PyQt6.QtWidgets import (
        QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
        QMenuBar, QStatusBar, QFileDialog, QProgressBar, QLabel,
        QMessageBox, QDockWidget,
    )
    from PyQt6.QtCore import Qt, QThread
    from PyQt6.QtGui import QAction, QDragEnterEvent, QDropEvent
    HAS_PYQT = True
except ImportError:
    HAS_PYQT = False

from beatforge.config import get_config

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow if HAS_PYQT else object):
    """BeatForge main application window."""

    def __init__(self, project=None, config=None):
        super().__init__()
        if not HAS_PYQT:
            return

        self.project = project
        self.config = config or get_config()

        self.setWindowTitle("BeatForge — 工业化音乐制作系统")
        self.resize(self.config.window_width, self.config.window_height)
        self.setAcceptDrops(True)

        self._init_ui()
        self._init_menu()
        self._init_status_bar()

    def _init_ui(self):
        """Initialize the main UI layout."""
        from beatforge.gui.widgets.waveform_widget import WaveformWidget
        from beatforge.gui.widgets.spectrogram_widget import SpectrogramWidget
        from beatforge.gui.widgets.stem_panel import StemPanel
        from beatforge.gui.widgets.analysis_panel import AnalysisPanel
        from beatforge.gui.widgets.generator_panel import GeneratorPanel
        from beatforge.gui.widgets.timeline_widget import TimelineWidget

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(8, 8, 8, 8)

        # Top area: waveform + spectrogram
        top_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: waveform
        self.waveform_widget = WaveformWidget()
        top_splitter.addWidget(self.waveform_widget)

        # Right: spectrogram
        self.spectrogram_widget = SpectrogramWidget()
        top_splitter.addWidget(self.spectrogram_widget)

        top_splitter.setSizes([700, 300])
        main_layout.addWidget(top_splitter, stretch=3)

        # Middle area: stem panel + analysis + generator
        mid_layout = QHBoxLayout()

        # Stem panel (left)
        self.stem_panel = StemPanel()
        mid_layout.addWidget(self.stem_panel, stretch=2)

        # Analysis panel (center)
        self.analysis_panel = AnalysisPanel()
        mid_layout.addWidget(self.analysis_panel, stretch=1)

        # Generator panel (right)
        self.generator_panel = GeneratorPanel()
        self.generator_panel.generate_clicked.connect(self._on_generate)
        mid_layout.addWidget(self.generator_panel, stretch=1)

        main_layout.addLayout(mid_layout, stretch=2)

        # Bottom: timeline
        self.timeline_widget = TimelineWidget()
        main_layout.addWidget(self.timeline_widget, stretch=2)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setStyleSheet(
            "QProgressBar { border: 1px solid #333; border-radius: 4px; text-align: center; }"
            "QProgressBar::chunk { background-color: #00ff88; }"
        )
        main_layout.addWidget(self.progress_bar)

    def _init_menu(self):
        """Initialize menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("File")

        import_action = QAction("Import Audio", self)
        import_action.setShortcut("Ctrl+I")
        import_action.triggered.connect(self._import_audio)
        file_menu.addAction(import_action)

        file_menu.addSeparator()

        export_action = QAction("Export to FL Studio", self)
        export_action.setShortcut("Ctrl+E")
        export_action.triggered.connect(self._export_flp)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        quit_action = QAction("Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # Pipeline menu
        pipeline_menu = menubar.addMenu("Pipeline")

        sep_action = QAction("Separate Stems", self)
        sep_action.triggered.connect(self._run_separation)
        pipeline_menu.addAction(sep_action)

        analyze_action = QAction("Analyze", self)
        analyze_action.triggered.connect(self._run_analysis)
        pipeline_menu.addAction(analyze_action)

        extract_action = QAction("Extract MIDI", self)
        extract_action.triggered.connect(self._run_extraction)
        pipeline_menu.addAction(extract_action)

        pipeline_menu.addSeparator()

        full_action = QAction("Run Full Pipeline", self)
        full_action.setShortcut("Ctrl+R")
        full_action.triggered.connect(self._run_full_pipeline)
        pipeline_menu.addAction(full_action)

        # Help menu
        help_menu = menubar.addMenu("Help")
        about_action = QAction("About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _init_status_bar(self):
        """Initialize status bar."""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready — Import an audio file to begin")

    # === Drag & Drop ===

    def dragEnterEvent(self, event: QDragEnterEvent if HAS_PYQT else None):
        if HAS_PYQT and event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and urls[0].toLocalFile():
                event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent if HAS_PYQT else None):
        if not HAS_PYQT:
            return
        urls = event.mimeData().urls()
        if urls:
            file_path = Path(urls[0].toLocalFile())
            if file_path.suffix.lower() in {".wav", ".mp3", ".flac", ".ogg"}:
                self._load_audio(file_path)

    # === Actions ===

    def _import_audio(self):
        if not HAS_PYQT:
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import Audio", "",
            "Audio Files (*.wav *.mp3 *.flac *.ogg *.m4a);;All Files (*)"
        )
        if file_path:
            self._load_audio(Path(file_path))

    def _load_audio(self, file_path: Path):
        """Load an audio file into the project."""
        import numpy as np

        logger.info(f"Loading audio: {file_path}")
        self.status_bar.showMessage(f"Loading: {file_path.name}")

        try:
            from beatforge.models.audio_track import AudioTrack
            from beatforge.models.project_state import BeatForgeProject
            from beatforge.utils.audio_io import AudioIO

            track = AudioTrack.from_file(file_path)

            if self.project is None:
                self.project = BeatForgeProject.create(
                    name=file_path.stem,
                    output_dir=file_path.parent / "beatforge_output",
                )

            self.project.reference_track = track

            # Display waveform
            audio, sr = AudioIO.read(file_path)
            self.waveform_widget.set_audio(audio, sr)

            self.status_bar.showMessage(f"Loaded: {file_path.name} ({track.duration:.1f}s, {track.sample_rate}Hz)")
            logger.info(f"Loaded: {file_path.name}")

        except Exception as e:
            logger.error(f"Failed to load audio: {e}")
            self.status_bar.showMessage(f"Error: {e}")

    def _run_separation(self):
        """Run stem separation."""
        if not self.project or not self.project.reference_track:
            QMessageBox.warning(self, "Warning", "Please import an audio file first")
            return

        self._show_progress("Separating stems...")
        self._run_worker("separation")

    def _run_analysis(self):
        """Run audio analysis."""
        if not self.project or not self.project.stems:
            QMessageBox.warning(self, "Warning", "Please separate stems first")
            return

        self._show_progress("Analyzing...")
        self._run_worker("analysis")

    def _run_extraction(self):
        """Run MIDI extraction."""
        if not self.project or not self.project.stems:
            QMessageBox.warning(self, "Warning", "Please separate stems first")
            return

        self._show_progress("Extracting MIDI...")
        self._run_worker("extraction")

    def _run_full_pipeline(self):
        """Run the full pipeline."""
        if not self.project or not self.project.reference_track:
            QMessageBox.warning(self, "Warning", "Please import an audio file first")
            return

        self._show_progress("Running full pipeline...")
        self._run_worker("full")

    def _on_generate(self, params: dict):
        """Handle AI generation request."""
        logger.info(f"Generate with params: {params}")
        self._show_progress("Generating with AI...")
        self._run_worker("generation", params)

    def _export_flp(self):
        """Export project to FL Studio."""
        if not self.project:
            QMessageBox.warning(self, "Warning", "No project to export")
            return

        try:
            from beatforge.assemblers.flp_builder import FLPBuilder
            builder = FLPBuilder()
            output = builder.execute(self.project)
            self.status_bar.showMessage(f"Exported: {output}")
            QMessageBox.information(self, "Export", f"Project exported to:\n{output}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def _show_about(self):
        QMessageBox.about(
            self, "About BeatForge",
            "BeatForge v0.1.0\n\n"
            "Reference-track-driven music production system.\n"
            "For Brazilian Funk, Phonk, and Hard Bass producers.\n\n"
            "Tech: Demucs + basic-pitch + MusicGen + pyflp"
        )

    # === Worker management ===

    def _show_progress(self, message: str):
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate
        self.status_bar.showMessage(message)

    def _hide_progress(self):
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 100)

    def _run_worker(self, task: str, params: dict = None):
        """Run a pipeline task in background thread."""
        from beatforge.gui.workers.separation_worker import SeparationWorker
        from beatforge.gui.workers.analysis_worker import AnalysisWorker
        from beatforge.gui.workers.extraction_worker import ExtractionWorker
        from beatforge.gui.workers.generation_worker import GenerationWorker

        worker = None

        if task == "separation":
            worker = SeparationWorker(self.project, self.config)
        elif task == "analysis":
            worker = AnalysisWorker(self.project)
        elif task == "extraction":
            worker = ExtractionWorker(self.project)
        elif task == "generation":
            worker = GenerationWorker(self.project, self.config)
        elif task == "full":
            # Run sequentially
            self._run_full_pipeline_async()
            return

        if worker:
            worker.finished.connect(lambda result: self._on_task_complete(task, result))
            worker.error.connect(lambda err: self._on_task_error(task, err))
            worker.progress.connect(self._on_task_progress)
            self._current_worker = worker
            worker.start()

    def _run_full_pipeline_async(self):
        """Run full pipeline step by step."""
        self._run_worker("separation")
        # The finished signal will chain to the next step

    def _on_task_complete(self, task: str, result):
        """Handle task completion."""
        self._hide_progress()

        if task == "separation":
            self.project.stems = result
            self.stem_panel.clear()
            for stem in result:
                self.stem_panel.add_stem(stem.name)
                self.timeline_widget.add_track(stem.name, stem.audio_track.duration)
            self.status_bar.showMessage(f"Separated {len(result)} stems")

            # Auto-run analysis
            self._run_worker("analysis")

        elif task == "analysis":
            if "audio" in result:
                self.project.analysis.update(result["audio"])
                for track_id, analysis in result["audio"].items():
                    if analysis.bpm > 0:
                        self.project.bpm = analysis.bpm
                        self.generator_panel.set_bpm(int(analysis.bpm))
                    if analysis.key:
                        self.project.key = analysis.key
                    self.analysis_panel.update_analysis(
                        analysis,
                        result.get("spectral", {}).get(track_id),
                    )
                    break
            self.status_bar.showMessage("Analysis complete")

        elif task == "extraction":
            self.project.midi_clips = result
            for clip in result:
                self.timeline_widget.add_track(f"MIDI_{clip.instrument_type}", clip.duration)
            self.status_bar.showMessage(f"Extracted {len(result)} MIDI clips")

        elif task == "generation":
            self.project.generated_elements.extend(result if isinstance(result, list) else [result])
            self.status_bar.showMessage(f"Generated {len(result)} elements")
            for elem in (result if isinstance(result, list) else [result]):
                if elem.audio_path:
                    self.timeline_widget.add_track("generated", elem.metadata.get("duration", 8))

    def _on_task_error(self, task: str, error: str):
        self._hide_progress()
        self.status_bar.showMessage(f"Error in {task}: {error}")
        logger.error(f"Task {task} failed: {error}")
        QMessageBox.critical(self, f"Error — {task}", error)

    def _on_task_progress(self, step: str, progress: float):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(int(progress * 100))
