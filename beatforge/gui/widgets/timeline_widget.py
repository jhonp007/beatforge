"""Multi-track timeline editor widget."""

try:
    from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QPainter, QColor, QPen
    HAS_PYQT = True
except ImportError:
    HAS_PYQT = False


class TimelineTrack(QWidget if HAS_PYQT else object):
    """Single track in the timeline."""

    COLORS = {
        "drums": QColor(255, 68, 68),
        "bass": QColor(68, 170, 255),
        "vocals": QColor(255, 68, 255),
        "guitar": QColor(68, 255, 68),
        "piano": QColor(255, 255, 68),
        "other": QColor(170, 170, 170),
        "generated": QColor(255, 102, 0),
    }

    def __init__(self, name: str, duration: float = 0, parent=None):
        super().__init__(parent)
        if not HAS_PYQT:
            return

        self.track_name = name
        self.duration = duration
        self.segments: list[tuple[float, float]] = []  # (start, end) pairs
        self.pixels_per_second = 50
        self.setMinimumHeight(30)
        self.setMaximumHeight(30)

    def add_segment(self, start: float, end: float):
        self.segments.append((start, end))
        self.update()

    def paintEvent(self, event):
        if not HAS_PYQT:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background
        painter.fillRect(self.rect(), QColor(30, 30, 50))

        # Track name
        painter.setPen(QPen(QColor(200, 200, 200)))
        painter.drawText(5, 20, self.track_name)

        # Segments
        color = self.COLORS.get(self.track_name, QColor(170, 170, 170))
        offset = 80  # pixels for label area

        for start, end in self.segments:
            x1 = offset + int(start * self.pixels_per_second)
            x2 = offset + int(end * self.pixels_per_second)
            painter.fillRect(x1, 2, x2 - x1, self.height() - 4, color)


class TimelineWidget(QWidget if HAS_PYQT else object):
    """Multi-track timeline editor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        if not HAS_PYQT:
            return

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.tracks: dict[str, TimelineTrack] = {}
        self.tracks_layout = QVBoxLayout()
        self.layout.addLayout(self.tracks_layout)
        self.layout.addStretch()

    def add_track(self, name: str, duration: float = 0):
        if not HAS_PYQT:
            return
        if name in self.tracks:
            return
        track = TimelineTrack(name, duration)
        self.tracks[name] = track
        self.tracks_layout.addWidget(track)

    def add_segment(self, track_name: str, start: float, end: float):
        if track_name in self.tracks:
            self.tracks[track_name].add_segment(start, end)

    def clear(self):
        if not HAS_PYQT:
            return
        for track in self.tracks.values():
            track.deleteLater()
        self.tracks.clear()
