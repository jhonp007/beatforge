"""Audio file I/O utilities."""

import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


class AudioIO:
    """Audio file reading, writing, and conversion."""

    @staticmethod
    def read(file_path: Path, sr: int = 22050, mono: bool = True) -> tuple[np.ndarray, int]:
        """Read audio file. Returns (samples, sample_rate)."""
        import librosa
        y, sr = librosa.load(str(file_path), sr=sr, mono=mono)
        return y, sr

    @staticmethod
    def write(file_path: Path, audio: np.ndarray, sr: int = 44100):
        """Write audio to WAV file."""
        import soundfile as sf
        file_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(file_path), audio, sr)
        logger.info(f"Saved audio: {file_path}")

    @staticmethod
    def get_info(file_path: Path) -> dict:
        """Get audio file info."""
        import soundfile as sf
        info = sf.info(str(file_path))
        return {
            "duration": info.duration,
            "sample_rate": info.samplerate,
            "channels": info.channels,
            "format": info.format,
            "frames": info.frames,
        }

    @staticmethod
    def normalize(audio: np.ndarray, peak: float = 0.95) -> np.ndarray:
        """Normalize audio to peak level."""
        max_val = np.abs(audio).max()
        if max_val > 0:
            return audio / max_val * peak
        return audio

    @staticmethod
    def resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
        """Resample audio."""
        import librosa
        return librosa.resample(audio, orig_sr=orig_sr, target_sr=target_sr)
