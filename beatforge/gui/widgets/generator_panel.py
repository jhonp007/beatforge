"""AI generation control panel."""

try:
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
        QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit, QGroupBox,
    )
    from PyQt6.QtCore import pyqtSignal
    HAS_PYQT = True
except ImportError:
    HAS_PYQT = False


class GeneratorPanel(QWidget if HAS_PYQT else object):
    """Control panel for AI music generation."""

    if HAS_PYQT:
        generate_clicked = pyqtSignal(dict)  # generation params

    def __init__(self, parent=None):
        super().__init__(parent)
        if not HAS_PYQT:
            return

        self.layout = QVBoxLayout(self)

        group = QGroupBox("AI Generator")
        g_layout = QVBoxLayout(group)

        # Style selector
        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("Style:"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["Brazilian Funk", "Phonk", "Hard Bass"])
        style_row.addWidget(self.style_combo)
        g_layout.addLayout(style_row)

        # Generation type
        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Drums", "Bass", "Melody", "Chords", "Full Mix"])
        type_row.addWidget(self.type_combo)
        g_layout.addLayout(type_row)

        # BPM
        bpm_row = QHBoxLayout()
        bpm_row.addWidget(QLabel("BPM:"))
        self.bpm_spin = QSpinBox()
        self.bpm_spin.setRange(60, 200)
        self.bpm_spin.setValue(130)
        bpm_row.addWidget(self.bpm_spin)
        g_layout.addLayout(bpm_row)

        # Duration
        dur_row = QHBoxLayout()
        dur_row.addWidget(QLabel("Duration (s):"))
        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setRange(1.0, 30.0)
        self.duration_spin.setValue(8.0)
        self.duration_spin.setSingleStep(1.0)
        dur_row.addWidget(self.duration_spin)
        g_layout.addLayout(dur_row)

        # Custom prompt
        g_layout.addWidget(QLabel("Custom Prompt (optional):"))
        self.prompt_edit = QLineEdit()
        self.prompt_edit.setPlaceholderText("e.g., heavy 808 bass with distortion")
        g_layout.addWidget(self.prompt_edit)

        # Generate button
        self.generate_btn = QPushButton("GENERATE")
        self.generate_btn.setStyleSheet(
            "QPushButton { background-color: #ff6600; color: white; font-weight: bold; "
            "padding: 10px; font-size: 14px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #ff8833; }"
        )
        self.generate_btn.clicked.connect(self._on_generate)
        g_layout.addWidget(self.generate_btn)

        self.layout.addWidget(group)
        self.layout.addStretch()

    def _on_generate(self):
        params = {
            "style": self.style_combo.currentText().lower().replace(" ", "_"),
            "type": self.type_combo.currentText().lower(),
            "bpm": self.bpm_spin.value(),
            "duration": self.duration_spin.value(),
            "prompt": self.prompt_edit.text(),
        }
        self.generate_clicked.emit(params)

    def set_bpm(self, bpm: int):
        if HAS_PYQT:
            self.bpm_spin.setValue(bpm)
