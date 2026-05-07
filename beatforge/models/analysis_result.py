"""Analysis result data models."""

from dataclasses import dataclass, field
import numpy as np


@dataclass
class ChordEvent:
    start_time: float
    end_time: float
    chord: str  # "Cmaj7", "Dm7", "G7"
    confidence: float


@dataclass
class SpectralProfile:
    bass_energy: float = 0.0        # 20-250Hz
    sub_bass_energy: float = 0.0    # 20-60Hz
    mid_energy: float = 0.0         # 250-4000Hz
    high_energy: float = 0.0        # 4000-20000Hz
    centroid: np.ndarray = field(default_factory=lambda: np.array([]))
    mfcc: np.ndarray = field(default_factory=lambda: np.array([]))
    mel_spectrogram: np.ndarray = field(default_factory=lambda: np.array([]))

    def to_dict(self) -> dict:
        """Serialize to JSON-compatible dict (numpy arrays become lists)."""
        return {
            "bass_energy": self.bass_energy,
            "sub_bass_energy": self.sub_bass_energy,
            "mid_energy": self.mid_energy,
            "high_energy": self.high_energy,
            "centroid_mean": float(self.centroid.mean()) if len(self.centroid) > 0 else 0.0,
            "mfcc_mean": self.mfcc.mean(axis=1).tolist() if self.mfcc.size > 0 else [],
        }


@dataclass
class AnalysisResult:
    track_id: str
    bpm: float = 0.0
    beat_positions: list[float] = field(default_factory=list)
    key: str = ""           # "C", "Am", "F#m"
    scale: str = ""         # "major", "minor"
    key_strength: float = 0.0
    chords: list[ChordEvent] = field(default_factory=list)
    spectral_profile: SpectralProfile = field(default_factory=SpectralProfile)

    def to_dict(self) -> dict:
        return {
            "track_id": self.track_id,
            "bpm": round(self.bpm, 1),
            "key": self.key,
            "scale": self.scale,
            "key_strength": round(self.key_strength, 3),
            "beat_count": len(self.beat_positions),
            "chord_count": len(self.chords),
            "chords": [
                {"start": c.start_time, "end": c.end_time, "chord": c.chord, "conf": round(c.confidence, 2)}
                for c in self.chords
            ],
            "spectral": self.spectral_profile.to_dict(),
        }
