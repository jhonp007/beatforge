"""Stem control panel — mute/solo/volume for each stem."""

try:
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
        QSlider, QGroupBox, QScrollArea,
    )
    from PyQt6.QtCore import Qt, pyqtSignal
    HAS_PYQT = True
except ImportError:
    HAS_PYQT = False


class StemControl(QWidget if HAS_PYQT else object):
    """Control for a single stem (mute/solo/volume)."""

    if HAS_PYQT:
        mute_changed = pyqtSignal(str, bool)
        solo_changed = pyqtSignal(str, bool)
        volume_changed = pyqtSignal(str, float)

    COLORS = {
        "drums": "#ff4444",
        "bass": "#44aaff",
        "vocals": "#ff44ff",
        "guitar": "#44ff44",
        "piano": "#ffff44",
        "other": "#aaaaaa",
    }

    def __init__(self, stem_name: str, parent=None):
        super().__init__(parent)
        if not HAS_PYQT:
            return

        self.stem_name = stem_name
        self._muted = False
        self._solo = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)

        color = self.COLORS.get(stem_name, "#aaaaaa")

        # Name label
        self.name_label = QLabel(stem_name.upper())
        self.name_label.setFixedWidth(60)
        self.name_label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 11px;")
        layout.addWidget(self.name_label)

        # Mute button
        self.mute_btn = QPushButton("M")
        self.mute_btn.setFixedSize(24, 24)
        self.mute_btn.setCheckable(True)
        self.mute_btn.toggled.connect(self._on_mute)
        layout.addWidget(self.mute_btn)

        # Solo button
        self.solo_btn = QPushButton("S")
        self.solo_btn.setFixedSize(24, 24)
        self.solo_btn.setCheckable(True)
        self.solo_btn.toggled.connect(self._on_solo)
        layout.addWidget(self.solo_btn)

        # Volume slider
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.setMinimumWidth(100)
        self.volume_slider.valueChanged.connect(self._on_volume)
        layout.addWidget(self.volume_slider)

        # Volume label
        self.vol_label = QLabel("80%")
        self.vol_label.setFixedWidth(35)
        layout.addWidget(self.vol_label)

    def _on_mute(self, checked):
        self._muted = checked
        self.mute_btn.setStyleSheet("background-color: #ff0000;" if checked else "")
        self.mute_changed.emit(self.stem_name, checked)

    def _on_solo(self, checked):
        self._solo = checked
        self.solo_btn.setStyleSheet("background-color: #ffff00; color: black;" if checked else "")
        self.solo_changed.emit(self.stem_name, checked)

    def _on_volume(self, value):
        self.vol_label.setText(f"{value}%")
        self.volume_changed.emit(self.stem_name, value / 100.0)


class StemPanel(QWidget if HAS_PYQT else object):
    """Panel containing controls for all stems."""

    def __init__(self, parent=None):
        super().__init__(parent)
        if not HAS_PYQT:
            return

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(4, 4, 4, 4)

        title = QLabel("STEMS")
        title.setStyleSheet("font-weight: bold; font-size: 12px; color: #888;")
        self.layout.addWidget(title)

        self.controls: dict[str, StemControl] = {}

    def add_stem(self, stem_name: str):
        if not HAS_PYQT:
            return
        if stem_name in self.controls:
            return
        control = StemControl(stem_name)
        self.controls[stem_name] = control
        self.layout.addWidget(control)

    def clear(self):
        if not HAS_PYQT:
            return
        for control in self.controls.values():
            control.deleteLater()
        self.controls.clear()
