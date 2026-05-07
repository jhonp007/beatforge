"""Spectral analysis — FFT, mel spectrogram, MFCC."""

import logging
from pathlib import Path

import numpy as np

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.analysis_result import SpectralProfile
from beatforge.exceptions import AnalysisError

logger = logging.getLogger(__name__)


class SpectralAnalyzer(PipelineStep):
    """Extract spectral features: frequency energy distribution, MFCC, mel spectrogram."""

    name = "spectral"

    def validate_input(self, project: BeatForgeProject) -> bool:
        if not project.stems:
            logger.error("No stems available for spectral analysis")
            return False
        return True

    def execute(self, project: BeatForgeProject) -> dict[str, SpectralProfile]:
        """Analyze spectral profile for each stem. Returns dict of track_id → SpectralProfile."""
        profiles = {}

        for i, stem in enumerate(project.stems):
            logger.info(f"Spectral analysis: {stem.name}")
            try:
                profile = self._analyze(stem.audio_track.file_path)
                profiles[stem.audio_track.id] = profile

                # Also update the AnalysisResult if it exists
                if stem.audio_track.id in project.analysis:
                    project.analysis[stem.audio_track.id].spectral_profile = profile

                self._set_progress((i + 1) / len(project.stems))
            except Exception as e:
                logger.warning(f"Spectral analysis failed for {stem.name}: {e}")

        return profiles

    def _analyze(self, audio_path: Path) -> SpectralProfile:
        import librosa

        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)

        # Frequency band energies
        S = np.abs(librosa.stft(y))
        freqs = librosa.fft_frequencies(sr=sr)

        sub_bass_mask = (freqs >= 20) & (freqs < 60)
        bass_mask = (freqs >= 60) & (freqs < 250)
        mid_mask = (freqs >= 250) & (freqs < 4000)
        high_mask = (freqs >= 4000) & (freqs < 20000)

        S_power = S ** 2
        total_energy = S_power.sum() + 1e-10

        sub_bass_energy = float(S_power[sub_bass_mask].sum() / total_energy)
        bass_energy = float(S_power[bass_mask].sum() / total_energy)
        mid_energy = float(S_power[mid_mask].sum() / total_energy)
        high_energy = float(S_power[high_mask].sum() / total_energy)

        # Spectral centroid over time
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]

        # MFCC (13 coefficients)
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)

        # Mel spectrogram
        mel_spec = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128)

        logger.info(
            f"  Energy: sub_bass={sub_bass_energy:.3f}, bass={bass_energy:.3f}, "
            f"mid={mid_energy:.3f}, high={high_energy:.3f}"
        )

        return SpectralProfile(
            bass_energy=bass_energy,
            sub_bass_energy=sub_bass_energy,
            mid_energy=mid_energy,
            high_energy=high_energy,
            centroid=centroid,
            mfcc=mfcc,
            mel_spectrogram=mel_spec,
        )
