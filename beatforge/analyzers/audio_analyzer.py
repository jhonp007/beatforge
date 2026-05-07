"""BPM, beat grid, and key detection."""

import logging
from pathlib import Path

import numpy as np

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.analysis_result import AnalysisResult
from beatforge.exceptions import AnalysisError

logger = logging.getLogger(__name__)


class AudioAnalyzer(PipelineStep):
    """Detect BPM, beat positions, and musical key."""

    name = "analysis"

    def validate_input(self, project: BeatForgeProject) -> bool:
        if not project.stems:
            logger.error("No stems available for analysis")
            return False
        return True

    def execute(self, project: BeatForgeProject) -> dict[str, AnalysisResult]:
        """Analyze each stem and return dict of track_id → AnalysisResult."""
        results = {}

        for i, stem in enumerate(project.stems):
            logger.info(f"Analyzing stem: {stem.name}")
            try:
                result = self._analyze_stem(stem)
                results[stem.audio_track.id] = result
                self._set_progress((i + 1) / len(project.stems))
            except Exception as e:
                logger.warning(f"Failed to analyze {stem.name}: {e}")

        return results

    def _analyze_stem(self, stem) -> AnalysisResult:
        import librosa

        audio_path = str(stem.audio_track.file_path)
        y, sr = librosa.load(audio_path, sr=22050, mono=True)

        # BPM detection
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        if hasattr(tempo, '__len__'):
            tempo = float(tempo[0]) if len(tempo) > 0 else 120.0
        else:
            tempo = float(tempo)
        beat_times = librosa.frames_to_time(beat_frames, sr=sr).tolist()

        # Key detection using chroma features
        key, scale, key_strength = self._detect_key(y, sr)

        logger.info(
            f"  {stem.name}: BPM={tempo:.1f}, Key={key} {scale} (strength={key_strength:.2f})"
        )

        return AnalysisResult(
            track_id=stem.audio_track.id,
            bpm=tempo,
            beat_positions=beat_times,
            key=key,
            scale=scale,
            key_strength=key_strength,
        )

    def _detect_key(self, y, sr) -> tuple[str, str, float]:
        """Detect musical key using chroma distribution matching."""
        import librosa

        # Compute chroma
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
        chroma_mean = chroma.mean(axis=1)

        # Krumhansl-Schmuckler key profiles
        major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
        minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

        key_names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

        best_corr = -1
        best_key = "C"
        best_scale = "major"

        for i in range(12):
            rotated = np.roll(chroma_mean, -i)
            # Normalize
            if rotated.std() > 0:
                corr_major = float(np.corrcoef(rotated, major_profile)[0, 1])
                corr_minor = float(np.corrcoef(rotated, minor_profile)[0, 1])
            else:
                corr_major = corr_minor = 0

            if corr_major > best_corr:
                best_corr = corr_major
                best_key = key_names[i]
                best_scale = "major"
            if corr_minor > best_corr:
                best_corr = corr_minor
                best_key = key_names[i]
                best_scale = "minor"

        return best_key, best_scale, max(best_corr, 0)
