"""Tests for audio analyzer."""

import pytest
from pathlib import Path

from beatforge.analyzers.audio_analyzer import AudioAnalyzer
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.audio_track import AudioTrack
from beatforge.models.stem import Stem


def test_key_detection():
    """Test key detection with a known sine wave."""
    analyzer = AudioAnalyzer()
    # The key detection method should handle any audio
    import numpy as np
    y = np.sin(2 * np.pi * 440 * np.linspace(0, 2, 44100))
    key, scale, strength = analyzer._detect_key(y, 22050)
    assert key in ["A", "C", "E"]  # A440 is A, could harmonically match others
    assert scale in ["major", "minor"]
    assert 0 <= strength <= 1


def test_analyzer_requires_stems(sample_project):
    analyzer = AudioAnalyzer()
    assert analyzer.validate_input(sample_project) is False
