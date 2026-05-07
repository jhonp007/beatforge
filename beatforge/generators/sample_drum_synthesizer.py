"""Sample-based drum synthesizer — render MIDI drums using real WAV samples.

Uses actual drum sample WAV files (Kicks, Snares, Hihats, etc.) instead of
procedural synthesis. Produces professional-quality output.

Usage:
    synth = SampleDrumSynthesizer("D:/path/to/Drum One Shots")
    samples = synth.scan_samples()  # Returns available samples per category
    synth.render(midi_path, output_path, kick="SD - Kick (Carnaval).wav", ...)
"""

import logging
from pathlib import Path
from dataclasses import dataclass, field

import numpy as np
import soundfile as sf
import pretty_midi

logger = logging.getLogger(__name__)

SR = 44100

# Map folder names to GM drum categories
FOLDER_TO_CATEGORY = {
    "Kicks": "kick",
    "Snares": "snare",
    "Hihats": "hihat",
    "Hihats/Closed": "hihat_c",
    "Hihats/Open": "hihat_o",
    "Claps": "clap",
    "Cowbells": "cowbell",
    "Crashes": "crash",
    "Impacts": "impact",
    "Percussions": "perc",
    "Rimshots": "rim",
    "Snaps": "snap",
    "Bass": "bass_hit",
}

# Map GM drum note numbers to sample categories
GM_NOTE_TO_CATEGORY = {
    35: "kick", 36: "kick",
    38: "snare", 40: "snare",
    37: "rim",
    39: "snap",
    42: "hihat_c", 44: "hihat_c",
    46: "hihat_o",
    49: "crash", 57: "crash",
    51: "cowbell", 56: "cowbell",
    34: "cowbell",
    41: "perc", 45: "perc", 47: "perc", 48: "perc", 50: "perc",
    52: "crash", 53: "cowbell", 54: "perc", 55: "crash",
    58: "perc", 59: "crash",
}

# Default sample assignments (which sample to use per category if not specified)
DEFAULT_ASSIGNMENTS = {
    "kick": 0,
    "snare": 0,
    "hihat_c": 0,
    "hihat_o": 0,
    "clap": 0,
    "cowbell": 0,
    "crash": 0,
    "perc": 0,
    "rim": 0,
    "snap": 0,
}


@dataclass
class SampleInfo:
    """Info about a single drum sample."""
    name: str           # Display name (e.g., "Carnaval")
    path: Path          # Full path to WAV file
    category: str       # GM category (kick, snare, hihat_c, etc.)
    folder: str         # Source folder name


@dataclass
class SampleBank:
    """Collection of all available drum samples, organized by category."""
    samples: dict[str, list[SampleInfo]] = field(default_factory=dict)

    def get_categories(self) -> list[str]:
        """Get list of available categories."""
        return sorted(self.samples.keys())

    def get_samples(self, category: str) -> list[SampleInfo]:
        """Get samples for a category."""
        return self.samples.get(category, [])

    def get_sample(self, category: str, index: int = 0) -> SampleInfo | None:
        """Get a specific sample by category and index."""
        samples = self.samples.get(category, [])
        if 0 <= index < len(samples):
            return samples[index]
        return samples[0] if samples else None

    def to_dict(self) -> dict:
        """Serialize for API response."""
        return {
            cat: [{"name": s.name, "index": i} for i, s in enumerate(samps)]
            for cat, samps in self.samples.items()
        }


class SampleDrumSynthesizer:
    """Render MIDI drum patterns using real WAV drum samples."""

    def __init__(self, samples_dir: str | Path | None = None):
        self.samples_dir = Path(samples_dir) if samples_dir else None
        self._sample_cache: dict[Path, tuple[np.ndarray, int]] = {}
        self._bank: SampleBank | None = None

    def scan_samples(self, samples_dir: str | Path | None = None) -> SampleBank:
        """Scan a directory for drum samples and organize by category.

        Expected folder structure:
            samples_dir/
                Kicks/
                    SD - Kick (Carnaval).wav
                    ...
                Snares/
                    SD - Snare (Brilha).wav
                    ...
                Hihats/
                    Closed/
                        SD - Closed Hi-Hat (Alegre).wav
                    Open/
                        SD - Open Hi-Hat (Flui).wav
                ...
        """
        scan_dir = Path(samples_dir) if samples_dir else self.samples_dir
        if not scan_dir or not scan_dir.exists():
            logger.warning(f"Samples directory not found: {scan_dir}")
            return SampleBank()

        bank = SampleBank()

        for wav_path in sorted(scan_dir.rglob("*.wav")):
            # Determine category from folder path
            rel = wav_path.relative_to(scan_dir)
            parts = list(rel.parent.parts)

            # Build category key
            if len(parts) == 1:
                folder = parts[0]
            elif len(parts) >= 2 and parts[0] == "Hihats":
                folder = f"Hihats/{parts[1]}"
            else:
                folder = parts[0] if parts else "unknown"

            category = FOLDER_TO_CATEGORY.get(folder)
            if not category:
                continue

            # Extract display name from filename
            name = wav_path.stem
            # Remove "SD - " prefix and category prefix
            for prefix in ["SD - ", f"{rel.parent.name} "]:
                if name.startswith(prefix):
                    name = name[len(prefix):]
            name = name.strip("() ")

            sample = SampleInfo(
                name=name,
                path=wav_path,
                category=category,
                folder=folder,
            )

            if category not in bank.samples:
                bank.samples[category] = []
            bank.samples[category].append(sample)

        self._bank = bank
        total = sum(len(v) for v in bank.samples.values())
        logger.info(f"Scanned {total} drum samples in {len(bank.samples)} categories")
        return bank

    def render(
        self,
        midi_path: Path,
        output_path: Path,
        assignments: dict[str, int] | None = None,
    ) -> Path:
        """Render a MIDI drum file to WAV using selected samples.

        Args:
            midi_path: Input MIDI file (drums)
            output_path: Output WAV path
            assignments: Dict of {category: sample_index} to select which
                        sample to use per category. Falls back to first available.

        Returns:
            Path to generated WAV file
        """
        if self._bank is None:
            if self.samples_dir:
                self.scan_samples()
            else:
                raise RuntimeError("No samples directory configured. Call scan_samples() first.")

        assignments = assignments or {}

        # Load MIDI
        midi = pretty_midi.PrettyMIDI(str(midi_path))
        duration = midi.get_end_time()
        if duration < 0.5:
            raise ValueError("MIDI too short")

        total_samples = int(duration * SR) + SR
        mix = np.zeros(total_samples, dtype=np.float64)

        # Process each drum note
        for inst in midi.instruments:
            for note in inst.notes:
                category = GM_NOTE_TO_CATEGORY.get(note.pitch)
                if not category:
                    continue

                # Get sample index from assignments
                idx = assignments.get(category, DEFAULT_ASSIGNMENTS.get(category, 0))

                # Find the sample
                sample_info = self._bank.get_sample(category, idx)
                if not sample_info:
                    # Try fallback categories
                    fallbacks = {
                        "hihat_c": "hihat", "hihat_o": "hihat",
                        "rim": "snare", "snap": "clap",
                        "bass_hit": "kick",
                    }
                    fb_cat = fallbacks.get(category)
                    if fb_cat:
                        sample_info = self._bank.get_sample(fb_cat, 0)

                if not sample_info:
                    continue

                # Load sample (with caching)
                sample_audio = self._load_sample(sample_info.path)
                if sample_audio is None:
                    continue

                # Apply velocity scaling
                vel_scale = max(20, min(127, note.velocity)) / 127.0
                scaled = sample_audio * vel_scale

                # Place in mix
                start = int(note.start * SR)
                end = min(start + len(scaled), total_samples)
                mix[start:end] += scaled[:end - start]

        # Normalize
        peak = np.abs(mix).max()
        if peak > 0.01:
            mix = mix / peak * 0.92

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), mix.astype(np.float32), SR)
        logger.info(f"Sample-based drum render: {output_path}")
        return output_path

    def _load_sample(self, path: Path) -> np.ndarray | None:
        """Load and cache a sample WAV file."""
        path_key = path
        if path_key in self._sample_cache:
            return self._sample_cache[path_key]

        try:
            data, sr = sf.read(str(path), dtype="float32")
            # Convert to mono
            if data.ndim > 1:
                data = data.mean(axis=1)
            # Resample if needed
            if sr != SR:
                from scipy.signal import resample
                num_samples = int(len(data) * SR / sr)
                data = resample(data, num_samples).astype(np.float32)

            self._sample_cache[path_key] = data
            return data
        except Exception as e:
            logger.warning(f"Failed to load sample {path}: {e}")
            return None

    def get_bank(self) -> SampleBank:
        """Get the current sample bank."""
        if self._bank is None:
            return self.scan_samples()
        return self._bank
