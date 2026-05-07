"""Frequency profile extraction for style matching."""

import logging
from pathlib import Path

import numpy as np

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.analysis_result import SpectralProfile

logger = logging.getLogger(__name__)


class FrequencyProfiler(PipelineStep):
    """Extract detailed frequency profiles for AI style matching."""

    name = "frequency_profiling"

    def execute(self, project: BeatForgeProject) -> dict:
        """Generate frequency profiles for all stems."""
        profiles = {}

        for i, stem in enumerate(project.stems):
            profile = self._profile(stem.audio_track.file_path)
            profiles[stem.name] = profile
            self._set_progress((i + 1) / len(project.stems))

        return profiles

    def _profile(self, audio_path: Path) -> dict:
        import librosa

        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)

        # Detailed frequency band analysis
        S = np.abs(librosa.stft(y, n_fft=4096))
        freqs = librosa.fft_frequencies(sr=sr, n_fft=4096)
        S_power = S ** 2

        bands = {
            "sub_bass": (20, 60),
            "bass": (60, 250),
            "low_mid": (250, 500),
            "mid": (500, 2000),
            "upper_mid": (2000, 4000),
            "presence": (4000, 6000),
            "brilliance": (6000, 20000),
        }

        total = S_power.sum() + 1e-10
        band_energies = {}
        for name, (lo, hi) in bands.items():
            mask = (freqs >= lo) & (freqs < hi)
            band_energies[name] = float(S_power[mask].sum() / total)

        # Spectral shape descriptors
        centroid = float(librosa.feature.spectral_centroid(y=y, sr=sr).mean())
        rolloff = float(librosa.feature.spectral_rolloff(y=y, sr=sr).mean())
        bandwidth = float(librosa.feature.spectral_bandwidth(y=y, sr=sr).mean())
        flatness = float(librosa.feature.spectral_flatness(y=y).mean())

        # Onset strength (for rhythm analysis)
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        onset_mean = float(onset_env.mean())
        onset_std = float(onset_env.std())

        return {
            "band_energies": band_energies,
            "centroid_hz": centroid,
            "rolloff_hz": rolloff,
            "bandwidth_hz": bandwidth,
            "flatness": flatness,
            "onset_strength_mean": onset_mean,
            "onset_strength_std": onset_std,
        }
