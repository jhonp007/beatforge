"""Mix engine — combine original stems with AI-generated tracks for comparison."""

import logging
from dataclasses import dataclass, field
from pathlib import Path
import uuid

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class TrackSlot:
    """A single track slot that can hold original or AI-generated audio."""
    name: str           # "drums", "bass", "melody", "chords"
    source: str         # "original" or "generated"
    audio_path: Path | None = None
    volume: float = 1.0  # 0.0 to 1.0
    muted: bool = False


@dataclass
class MixPreset:
    """A named combination of track slots."""
    name: str
    description: str
    slots: dict[str, TrackSlot]  # track_name -> TrackSlot


@dataclass
class MixState:
    """Current state of the mix — which tracks are original vs generated."""
    project_id: str
    slots: dict[str, TrackSlot] = field(default_factory=dict)

    def get_active_tracks(self) -> list[TrackSlot]:
        """Return non-muted tracks with valid audio paths."""
        return [s for s in self.slots.values() if not s.muted and s.audio_path and s.audio_path.exists()]

    def to_dict(self) -> dict:
        return {
            "slots": {
                name: {
                    "name": slot.name,
                    "source": slot.source,
                    "volume": slot.volume,
                    "muted": slot.muted,
                    "has_audio": slot.audio_path is not None and slot.audio_path.exists(),
                }
                for name, slot in self.slots.items()
            }
        }


class MixEngine:
    """Engine for mixing and comparing original vs AI-generated tracks."""

    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate

    def create_mix_state(
        self,
        project_id: str,
        original_stems: dict[str, Path],
        generated_tracks: dict[str, Path],
    ) -> MixState:
        """Create initial mix state with all tracks set to 'original'."""
        state = MixState(project_id=project_id)

        for name, path in original_stems.items():
            state.slots[name] = TrackSlot(
                name=name,
                source="original",
                audio_path=path,
            )

        # Store generated paths but don't activate them
        for name, path in generated_tracks.items():
            slot_name = f"gen_{name}"
            state.slots[slot_name] = TrackSlot(
                name=slot_name,
                source="generated",
                audio_path=path,
                muted=True,  # Muted by default
            )

        return state

    def set_slot_source(self, state: MixState, track_name: str, source: str):
        """Switch a track between original and generated."""
        if track_name in state.slots:
            state.slots[track_name].source = source

    def set_slot_mute(self, state: MixState, track_name: str, muted: bool):
        """Mute or unmute a track."""
        if track_name in state.slots:
            state.slots[track_name].muted = muted

    def set_slot_volume(self, state: MixState, track_name: str, volume: float):
        """Set volume for a track (0.0 to 1.0)."""
        if track_name in state.slots:
            state.slots[track_name].volume = max(0.0, min(1.0, volume))

    def render_mix(
        self,
        state: MixState,
        output_path: Path,
        max_duration: float | None = None,
    ) -> Path:
        """Render current mix state to a single WAV file."""
        import soundfile as sf

        active = state.get_active_tracks()
        if not active:
            raise ValueError("No active tracks to mix")

        # Load all audio files
        audio_data = []
        for slot in active:
            try:
                data, sr = sf.read(str(slot.audio_path), dtype="float32")
                # Ensure stereo
                if data.ndim == 1:
                    data = np.column_stack([data, data])
                # Resample if needed
                if sr != self.sample_rate:
                    from scipy.signal import resample
                    ratio = self.sample_rate / sr
                    new_len = int(len(data) * ratio)
                    data = resample(data, new_len, axis=0)
                # Apply volume
                data = data * slot.volume
                audio_data.append(data)
            except Exception as e:
                logger.warning(f"Failed to load {slot.name}: {e}")

        if not audio_data:
            raise ValueError("No valid audio data to mix")

        # Find common length
        min_len = min(len(d) for d in audio_data)
        if max_duration:
            max_samples = int(max_duration * self.sample_rate)
            min_len = min(min_len, max_samples)

        # Mix by summing
        mixed = np.zeros((min_len, 2), dtype=np.float32)
        for data in audio_data:
            mixed += data[:min_len]

        # Normalize to prevent clipping
        peak = np.abs(mixed).max()
        if peak > 0.95:
            mixed = mixed / peak * 0.95

        # Save
        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), mixed, self.sample_rate)
        logger.info(f"Mix rendered: {output_path}")

        return output_path

    def get_comparison_presets(
        self,
        original_stems: dict[str, Path],
        generated_tracks: dict[str, Path],
    ) -> list[MixPreset]:
        """Generate comparison presets for A/B testing."""
        presets = []

        # Preset 1: All Original
        slots = {}
        for name, path in original_stems.items():
            slots[name] = TrackSlot(name=name, source="original", audio_path=path)
        presets.append(MixPreset(
            name="All Original",
            description="Original reference track (all stems)",
            slots=slots,
        ))

        # Preset 2: All AI Generated
        slots = {}
        for name, path in original_stems.items():
            gen_key = name
            if gen_key in generated_tracks:
                slots[name] = TrackSlot(name=name, source="generated", audio_path=generated_tracks[gen_key])
            else:
                slots[name] = TrackSlot(name=name, source="original", audio_path=path)
        presets.append(MixPreset(
            name="All AI Generated",
            description="All tracks replaced with AI-generated versions",
            slots=slots,
        ))

        # Preset 3-6: Replace one track at a time
        for replace_name in ["drums", "bass", "melody", "chords"]:
            if replace_name not in generated_tracks:
                continue
            slots = {}
            for name, path in original_stems.items():
                if name == replace_name:
                    slots[name] = TrackSlot(name=name, source="generated", audio_path=generated_tracks[replace_name])
                else:
                    slots[name] = TrackSlot(name=name, source="original", audio_path=path)
            presets.append(MixPreset(
                name=f"AI {replace_name.title()} Only",
                description=f"Replace only {replace_name} with AI version, keep others original",
                slots=slots,
            ))

        # Preset 7: AI rhythm section (drums + bass)
        slots = {}
        for name, path in original_stems.items():
            if name in ("drums", "bass") and name in generated_tracks:
                slots[name] = TrackSlot(name=name, source="generated", audio_path=generated_tracks[name])
            else:
                slots[name] = TrackSlot(name=name, source="original", audio_path=path)
        presets.append(MixPreset(
            name="AI Rhythm Section",
            description="AI drums + AI bass, original melody + chords",
            slots=slots,
        ))

        # Preset 8: AI harmonic section (melody + chords)
        slots = {}
        for name, path in original_stems.items():
            if name in ("melody", "chords") and name in generated_tracks:
                slots[name] = TrackSlot(name=name, source="generated", audio_path=generated_tracks[name])
            else:
                slots[name] = TrackSlot(name=name, source="original", audio_path=path)
        presets.append(MixPreset(
            name="AI Harmonic Section",
            description="AI melody + AI chords, original drums + bass",
            slots=slots,
        ))

        return presets
