"""Analysis results display panel."""

try:
    from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QGroupBox, QGridLayout
    HAS_PYQT = True
except ImportError:
    HAS_PYQT = False


class AnalysisPanel(QWidget if HAS_PYQT else object):
    """Display analysis results: BPM, key, chords, spectral info."""

    def __init__(self, parent=None):
        super().__init__(parent)
        if not HAS_PYQT:
            return

        self.layout = QVBoxLayout(self)

        # Analysis group
        group = QGroupBox("Analysis Results")
        grid = QGridLayout(group)

        # BPM
        grid.addWidget(QLabel("BPM:"), 0, 0)
        self.bpm_label = QLabel("--")
        self.bpm_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #00ff88;")
        grid.addWidget(self.bpm_label, 0, 1)

        # Key
        grid.addWidget(QLabel("Key:"), 1, 0)
        self.key_label = QLabel("--")
        self.key_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #ff8800;")
        grid.addWidget(self.key_label, 1, 1)

        # Scale
        grid.addWidget(QLabel("Scale:"), 2, 0)
        self.scale_label = QLabel("--")
        grid.addWidget(self.scale_label, 2, 1)

        # Chords
        grid.addWidget(QLabel("Chords:"), 3, 0)
        self.chords_label = QLabel("--")
        self.chords_label.setWordWrap(True)
        grid.addWidget(self.chords_label, 3, 1)

        # Energy
        grid.addWidget(QLabel("Bass Energy:"), 4, 0)
        self.bass_label = QLabel("--")
        grid.addWidget(self.bass_label, 4, 1)

        grid.addWidget(QLabel("Sub Bass:"), 5, 0)
        self.sub_bass_label = QLabel("--")
        grid.addWidget(self.sub_bass_label, 5, 1)

        self.layout.addWidget(group)
        self.layout.addStretch()

    def update_analysis(self, analysis_result, spectral_profile=None):
        """Update display with analysis results."""
        if not HAS_PYQT:
            return

        self.bpm_label.setText(f"{analysis_result.bpm:.1f}")
        self.key_label.setText(f"{analysis_result.key}")
        self.scale_label.setText(analysis_result.scale)

        if analysis_result.chords:
            chord_str = " → ".join(c.chord for c in analysis_result.chords[:8])
            self.chords_label.setText(chord_str)

        if spectral_profile:
            self.bass_label.setText(f"{spectral_profile.bass_energy:.1%}")
            self.sub_bass_label.setText(f"{spectral_profile.sub_bass_energy:.1%}")

    def clear(self):
        if not HAS_PYQT:
            return
        self.bpm_label.setText("--")
        self.key_label.setText("--")
        self.scale_label.setText("--")
        self.chords_label.setText("--")
        self.bass_label.setText("--")
        self.sub_bass_label.setText("--")
