"""MIDI clip data models."""

from dataclasses import dataclass, field
from pathlib import Path
import uuid


@dataclass
class MIDINote:
    pitch: int          # 0-127
    start_time: float   # seconds
    end_time: float     # seconds
    velocity: int       # 0-127
    channel: int = 0


@dataclass
class MIDIClip:
    id: str
    file_path: Path
    source_stem_id: str
    instrument_type: str  # "drums", "bass", "melody", "chords"
    tempo: float
    notes: list[MIDINote] = field(default_factory=list)
    duration: float = 0.0

    @classmethod
    def create(
        cls,
        file_path: Path,
        source_stem_id: str,
        instrument_type: str,
        tempo: float,
        notes: list[MIDINote] | None = None,
        duration: float = 0.0,
    ) -> "MIDIClip":
        return cls(
            id=str(uuid.uuid4()),
            file_path=file_path,
            source_stem_id=source_stem_id,
            instrument_type=instrument_type,
            tempo=tempo,
            notes=notes or [],
            duration=duration,
        )
