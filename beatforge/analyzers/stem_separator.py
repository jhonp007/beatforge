"""Stem separation using Demucs v4."""

import logging
from pathlib import Path
import uuid

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.audio_track import AudioTrack
from beatforge.models.stem import Stem
from beatforge.models.project_state import BeatForgeProject
from beatforge.exceptions import SeparationError

logger = logging.getLogger(__name__)

# Demucs model → stem names mapping
STEM_NAMES_4 = ["drums", "bass", "vocals", "other"]
STEM_NAMES_6 = ["drums", "bass", "vocals", "guitar", "piano", "other"]


class StemSeparator(PipelineStep):
    """Separate audio into stems using Demucs v4."""

    name = "separation"

    def __init__(
        self,
        model_name: str = "htdemucs_ft",
        device: str = "auto",
        shifts: int = 1,
        overlap: float = 0.25,
        gpu_manager=None,
    ):
        super().__init__(gpu_manager)
        self.model_name = model_name
        self.device = device
        self.shifts = shifts
        self.overlap = overlap

    def validate_input(self, project: BeatForgeProject) -> bool:
        if project.reference_track is None:
            logger.error("No reference track loaded")
            return False
        if not project.reference_track.file_path.exists():
            logger.error(f"Reference file not found: {project.reference_track.file_path}")
            return False
        return True

    def execute(self, project: BeatForgeProject) -> list[Stem]:
        """Run Demucs separation and return list of Stem objects."""
        source = project.reference_track
        output_dir = project.output_dir / "stems"
        output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Separating '{source.file_path.name}' with model={self.model_name}")
        self._set_progress(0.0)

        try:
            stems = self._run_demucs(source.file_path, output_dir, source.id)
            self._set_progress(1.0)
            logger.info(f"Separated into {len(stems)} stems: {[s.name for s in stems]}")
            return stems
        except Exception as e:
            raise SeparationError(f"Stem separation failed: {e}") from e

    def _run_demucs(
        self, audio_path: Path, output_dir: Path, source_id: str
    ) -> list[Stem]:
        """Run Demucs separation using subprocess or Python API."""
        import torch
        from demucs.pretrained import get_model
        from demucs.apply import apply_model
        import torchaudio

        # Resolve device
        if self.device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            device = self.device

        logger.info(f"Using device: {device}, model: {self.model_name}")

        # Load model
        model = get_model(self.model_name)
        model.to(device)
        model.eval()

        # Load audio
        waveform, sr = torchaudio.load(str(audio_path))

        # Resample if needed
        if sr != model.samplerate:
            logger.info(f"Resampling {sr} → {model.samplerate}")
            resampler = torchaudio.transforms.Resample(sr, model.samplerate)
            waveform = resampler(waveform)

        # Ensure stereo
        if waveform.shape[0] == 1:
            waveform = waveform.repeat(2, 1)

        # Add batch dimension
        waveform = waveform.unsqueeze(0).to(device)

        self._set_progress(0.2)

        # Run separation
        with torch.no_grad():
            sources = apply_model(
                model,
                waveform,
                shifts=self.shifts,
                overlap=self.overlap,
                progress=True,
            )

        self._set_progress(0.8)

        # sources shape: (batch, n_sources, channels, samples)
        sources = sources[0]  # Remove batch dim

        # Get stem names for this model
        stem_names = model.sources if hasattr(model, "sources") else STEM_NAMES_6
        if len(stem_names) != sources.shape[0]:
            stem_names = STEM_NAMES_6[: sources.shape[0]]

        # Save each stem
        stems = []
        for i, name in enumerate(stem_names):
            stem_audio = sources[i].cpu()
            stem_path = output_dir / f"{name}.wav"

            # Normalize
            peak = stem_audio.abs().max()
            if peak > 0:
                stem_audio = stem_audio / peak * 0.95

            torchaudio.save(str(stem_path), stem_audio, model.samplerate)

            track = AudioTrack(
                id=str(uuid.uuid4()),
                file_path=stem_path,
                sample_rate=model.samplerate,
                duration=stem_audio.shape[1] / model.samplerate,
                channels=stem_audio.shape[0],
                format="wav",
            )
            stems.append(Stem.create(name=name, audio_track=track, source_track_id=source_id))
            logger.info(f"Saved stem: {stem_path}")

        self._set_progress(0.95)
        return stems
