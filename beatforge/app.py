"""BeatForge application entry point."""

import sys
import logging

from beatforge.utils.logging_config import setup_logging
from beatforge.config import get_config

logger = logging.getLogger(__name__)


def main():
    """Launch BeatForge GUI."""
    setup_logging()
    logger.info("Starting BeatForge v0.1.0")

    config = get_config()

    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QFont
        from beatforge.gui.main_window import MainWindow
        from beatforge.gui.styles.dark_theme import apply_dark_theme

        app = QApplication(sys.argv)
        app.setApplicationName("BeatForge")
        app.setApplicationVersion("0.1.0")

        # Apply dark theme
        apply_dark_theme(app)

        # Set font
        font = QFont("Segoe UI", 10)
        app.setFont(font)

        # Create main window
        window = MainWindow(config=config)
        window.show()

        sys.exit(app.exec())

    except ImportError as e:
        logger.error(f"PyQt6 not available: {e}")
        print("Error: PyQt6 is required for the GUI.")
        print("Install with: pip install PyQt6")
        print("\nAlternatively, use the CLI mode:")
        print("  python -m beatforge.cli <audio_file>")
        sys.exit(1)


def run_cli(audio_path: str, output_dir: str = None):
    """Run BeatForge pipeline from command line (no GUI)."""
    from pathlib import Path

    setup_logging()
    config = get_config()

    audio_file = Path(audio_path)
    if not audio_file.exists():
        print(f"Error: File not found: {audio_file}")
        sys.exit(1)

    from beatforge.models.project_state import BeatForgeProject
    from beatforge.models.audio_track import AudioTrack
    from beatforge.core.pipeline import PipelineEngine
    from beatforge.analyzers.stem_separator import StemSeparator
    from beatforge.analyzers.audio_analyzer import AudioAnalyzer
    from beatforge.analyzers.spectral_analyzer import SpectralAnalyzer
    from beatforge.extractors.midi_extractor import MidiExtractor
    from beatforge.assemblers.flp_builder import FLPBuilder
    from beatforge.assemblers.file_organizer import FileOrganizer

    # Create project
    out_dir = Path(output_dir) if output_dir else audio_file.parent / "beatforge_output"
    project = BeatForgeProject.create(name=audio_file.stem, output_dir=out_dir)
    project.reference_track = AudioTrack.from_file(audio_file)

    print(f"BeatForge CLI — Processing: {audio_file.name}")
    print(f"Output: {project.output_dir}")

    # Build pipeline
    engine = PipelineEngine(project, config)
    engine.register_step("separation", StemSeparator())
    engine.register_step("analysis", AudioAnalyzer())
    engine.register_step("spectral", SpectralAnalyzer())
    engine.register_step("extraction", MidiExtractor())
    engine.register_step("assembly", FLPBuilder())

    def on_progress(step, prog):
        bar = "█" * int(prog * 20) + "░" * (20 - int(prog * 20))
        print(f"  [{bar}] {step}: {prog:.0%}")

    engine.on_progress(on_progress)

    try:
        engine.run(end_step="assembly")
        print(f"\nDone! Output at: {project.output_dir}")
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        audio = sys.argv[1]
        out = sys.argv[2] if len(sys.argv) > 2 else None
        run_cli(audio, out)
    else:
        main()
