"""Spectrogram visualization widget."""

import numpy as np

try:
    from PyQt6.QtWidgets import QWidget, QVBoxLayout
    import pyqtgraph as pg
    HAS_PYQTGRAPH = True
except ImportError:
    HAS_PYQTGRAPH = False


class SpectrogramWidget(QWidget if HAS_PYQTGRAPH else object):
    """Display mel spectrogram as a heatmap."""

    def __init__(self, parent=None):
        super().__init__(parent)
        if not HAS_PYQTGRAPH:
            return

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.graphics_widget = pg.GraphicsLayoutWidget()
        self.view = self.graphics_widget.addViewBox()
        self.img = pg.ImageItem()
        self.view.addItem(self.img)

        # Colormap
        cmap = pg.colormap.get("inferno")
        if cmap:
            self.img.setLookupTable(cmap.getLookupTable())

        self.layout.addWidget(self.graphics_widget)

    def set_spectrogram(self, mel_spec: np.ndarray, sr: int = 22050, hop_length: int = 512):
        """Display mel spectrogram."""
        if not HAS_PYQTGRAPH:
            return

        # Convert to dB
        spec_db = 10 * np.log10(mel_spec + 1e-10)

        # Normalize
        spec_db = (spec_db - spec_db.min()) / (spec_db.max() - spec_db.min() + 1e-10)

        # Flip vertically (low frequencies at bottom)
        spec_db = spec_db[::-1]

        self.img.setImage(spec_db)

        # Set scale
        duration = mel_spec.shape[1] * hop_length / sr
        self.img.resetTransform()
        self.img.scale(duration / mel_spec.shape[1], 1.0 / mel_spec.shape[0])

    def clear(self):
        if HAS_PYQTGRAPH:
            self.img.clear()
