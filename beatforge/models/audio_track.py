"""Audio track data model."""

from dataclasses import dataclass
from pathlib import Path
import uuid


@dataclass
class AudioTrack:
    id: str
    file_path: Path
    sample_rate: int
    duration: float
    channels: int
    format: str  # "wav", "mp3", "flac"

    @classmethod
    def from_file(cls, file_path: Path) -> "AudioTrack":
        """Create AudioTrack by probing the file."""
        import soundfile as sf

        info = sf.info(str(file_path))
        return cls(
            id=str(uuid.uuid4()),
            file_path=file_path,
            sample_rate=info.samplerate,
            duration=info.duration,
            channels=info.channels,
            format=file_path.suffix.lstrip(".").lower(),
        )
