"""Stem data model."""

from dataclasses import dataclass
from enum import Enum
import uuid

from .audio_track import AudioTrack


class StemName(str, Enum):
    DRUMS = "drums"
    BASS = "bass"
    VOCALS = "vocals"
    GUITAR = "guitar"
    PIANO = "piano"
    OTHER = "other"


@dataclass
class Stem:
    id: str
    name: str
    audio_track: AudioTrack
    source_track_id: str
    volume_db: float = 0.0

    @classmethod
    def create(
        cls,
        name: str,
        audio_track: AudioTrack,
        source_track_id: str,
        volume_db: float = 0.0,
    ) -> "Stem":
        return cls(
            id=str(uuid.uuid4()),
            name=name,
            audio_track=audio_track,
            source_track_id=source_track_id,
            volume_db=volume_db,
        )
