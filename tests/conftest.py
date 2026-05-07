"""Shared test fixtures."""

import pytest
from pathlib import Path
import tempfile

from beatforge.models.audio_track import AudioTrack
from beatforge.models.stem import Stem
from beatforge.models.project_state import BeatForgeProject


@pytest.fixture
def tmp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def sample_project(tmp_dir):
    """Create a sample project for testing."""
    project = BeatForgeProject.create("test_project", output_dir=tmp_dir / "output")
    return project


@pytest.fixture
def sample_audio_file(tmp_dir):
    """Create a minimal WAV file for testing."""
    import numpy as np
    import soundfile as sf

    sr = 22050
    duration = 2.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    audio = 0.5 * np.sin(2 * np.pi * 440 * t)  # 440Hz sine wave

    path = tmp_dir / "test_audio.wav"
    sf.write(str(path), audio, sr)
    return path
