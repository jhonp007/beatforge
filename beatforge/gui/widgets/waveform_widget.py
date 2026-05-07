"""Waveform display widget."""

import numpy as np

try:
    from PyQt6.QtWidgets import QWidget, QVBoxLayout
    from PyQt6.QtCore import Qt
    import pyqtgraph as pg
    HAS_PYQTGRAPH = True
except ImportError:
    HAS_PYQTGRAPH = False


class WaveformWidget(QWidget if HAS_PYQTGRAPH else object):
    """Display audio waveform with zoom and scroll."""

    def __init__(self, parent=None):
        super().__init__(parent)
        if not HAS_PYQTGRAPH:
            return

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("#1a1a2e")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setLabel("left", "Amplitude")
        self.plot_widget.setLabel("bottom", "Time (s)")
        self.plot_widget.setYRange(-1, 1)

        self.plot_item = self.plot_widget.getPlotItem()
        self.curve = self.plot_item.plot(pen=pg.mkPen("#00ff88", width=1))

        self.layout.addWidget(self.plot_widget)
        self._audio_data = None
        self._sample_rate = 22050

    def set_audio(self, audio: np.ndarray, sr: int = 22050):
        """Load audio data for display."""
        if not HAS_PYQTGRAPH:
            return

        self._audio_data = audio
        self._sample_rate = sr

        # Downsample for display
        max_points = 10000
        if len(audio) > max_points:
            step = len(audio) // max_points
            display_data = audio[::step]
            times = np.arange(len(display_data)) * step / sr
        else:
            display_data = audio
            times = np.arange(len(audio)) / sr

        self.curve.setData(times, display_data)
        self.plot_widget.setXRange(0, times[-1] if len(times) > 0 else 1)

    def clear(self):
        """Clear the waveform display."""
        if HAS_PYQTGRAPH:
            self.curve.clear()
            self._audio_data = None
