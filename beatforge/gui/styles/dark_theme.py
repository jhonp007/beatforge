"""Dark theme for BeatForge GUI."""

DARK_THEME_QSS = """
QMainWindow {
    background-color: #0f0f1a;
    color: #e0e0e0;
}

QWidget {
    background-color: #0f0f1a;
    color: #e0e0e0;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 12px;
}

QGroupBox {
    border: 1px solid #333355;
    border-radius: 4px;
    margin-top: 8px;
    padding-top: 12px;
    font-weight: bold;
    color: #8888aa;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}

QPushButton {
    background-color: #2a2a4a;
    border: 1px solid #444466;
    border-radius: 4px;
    padding: 6px 12px;
    color: #e0e0e0;
}

QPushButton:hover {
    background-color: #3a3a5a;
    border-color: #555577;
}

QPushButton:pressed {
    background-color: #1a1a3a;
}

QPushButton:checked {
    background-color: #4a4a6a;
}

QSlider::groove:horizontal {
    height: 6px;
    background: #333355;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    width: 14px;
    height: 14px;
    background: #00ff88;
    border-radius: 7px;
    margin: -4px 0;
}

QComboBox {
    background-color: #2a2a4a;
    border: 1px solid #444466;
    border-radius: 4px;
    padding: 4px 8px;
    color: #e0e0e0;
}

QComboBox::drop-down {
    border: none;
}

QComboBox QAbstractItemView {
    background-color: #2a2a4a;
    color: #e0e0e0;
    selection-background-color: #4a4a6a;
}

QLineEdit {
    background-color: #1a1a2e;
    border: 1px solid #444466;
    border-radius: 4px;
    padding: 4px 8px;
    color: #e0e0e0;
}

QLineEdit:focus {
    border-color: #00ff88;
}

QSpinBox, QDoubleSpinBox {
    background-color: #2a2a4a;
    border: 1px solid #444466;
    border-radius: 4px;
    padding: 2px 4px;
    color: #e0e0e0;
}

QProgressBar {
    background-color: #1a1a2e;
    border: 1px solid #333355;
    border-radius: 4px;
    text-align: center;
    color: #e0e0e0;
}

QProgressBar::chunk {
    background-color: #00ff88;
    border-radius: 3px;
}

QScrollArea {
    border: none;
}

QScrollBar:vertical {
    background: #0f0f1a;
    width: 8px;
}

QScrollBar::handle:vertical {
    background: #444466;
    border-radius: 4px;
    min-height: 20px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QLabel {
    color: #e0e0e0;
}

QMenuBar {
    background-color: #151528;
    color: #e0e0e0;
    border-bottom: 1px solid #333355;
}

QMenuBar::item:selected {
    background-color: #3a3a5a;
}

QMenu {
    background-color: #2a2a4a;
    color: #e0e0e0;
    border: 1px solid #444466;
}

QMenu::item:selected {
    background-color: #4a4a6a;
}

QStatusBar {
    background-color: #151528;
    color: #888888;
    border-top: 1px solid #333355;
}
"""


def apply_dark_theme(app):
    """Apply dark theme to QApplication."""
    app.setStyleSheet(DARK_THEME_QSS)
