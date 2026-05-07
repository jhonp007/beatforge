"""Project state and generation request/result models."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import uuid

from .audio_track import AudioTrack
from .stem import Stem
from .analysis_result import AnalysisResult, SpectralProfile
from .midi_clip import MIDIClip


@dataclass
class GenerationRequest:
    id: str
    type: str  # "melody", "drums", "bass", "chords", "full_mix"
    prompt: str
    bpm: float
    key: str
    duration: float
    reference_profile: SpectralProfile | None = None
    style_tags: list[str] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        type: str,
        prompt: str,
        bpm: float,
        key: str,
        duration: float,
        reference_profile: SpectralProfile | None = None,
        style_tags: list[str] | None = None,
    ) -> "GenerationRequest":
        return cls(
            id=str(uuid.uuid4()),
            type=type,
            prompt=prompt,
            bpm=bpm,
            key=key,
            duration=duration,
            reference_profile=reference_profile,
            style_tags=style_tags or [],
        )


@dataclass
class GenerationResult:
    request_id: str
    audio_path: Path | None = None
    midi_path: Path | None = None
    metadata: dict = field(default_factory=dict)


@dataclass
class BeatForgeProject:
    id: str
    name: str
    created_at: datetime = field(default_factory=datetime.now)
    modified_at: datetime = field(default_factory=datetime.now)
    reference_track: AudioTrack | None = None
    stems: list[Stem] = field(default_factory=list)
    analysis: dict[str, AnalysisResult] = field(default_factory=dict)
    midi_clips: list[MIDIClip] = field(default_factory=list)
    generated_elements: list[GenerationResult] = field(default_factory=list)
    output_dir: Path = field(default_factory=lambda: Path.cwd() / "output")
    bpm: float = 0.0
    key: str = ""

    @classmethod
    def create(cls, name: str, output_dir: Path | None = None) -> "BeatForgeProject":
        proj_id = str(uuid.uuid4())
        out = output_dir or Path.cwd() / "output" / name.replace(" ", "_")
        return cls(id=proj_id, name=name, output_dir=out)

    def get_stem(self, name: str) -> Stem | None:
        for s in self.stems:
            if s.name == name:
                return s
        return None

    def get_analysis(self, track_id: str) -> AnalysisResult | None:
        return self.analysis.get(track_id)

    def update_modified(self):
        self.modified_at = datetime.now()
