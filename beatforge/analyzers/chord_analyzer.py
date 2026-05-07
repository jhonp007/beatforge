"""Chord progression detection."""

import logging

import numpy as np

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.analysis_result import ChordEvent, AnalysisResult
from beatforge.exceptions import AnalysisError

logger = logging.getLogger(__name__)

# Chord templates (major, minor, 7th)
CHORD_TEMPLATES = {
    "maj":  [1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0],
    "min":  [1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0],
    "7":    [1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0],
    "maj7": [1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1],
    "min7": [1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0],
}
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


class ChordAnalyzer(PipelineStep):
    """Detect chord progressions using chroma template matching."""

    name = "chord_analysis"

    def validate_input(self, project: BeatForgeProject) -> bool:
        if not project.stems:
            return False
        return True

    def execute(self, project: BeatForgeProject) -> dict[str, list[ChordEvent]]:
        """Detect chords for each stem. Returns dict of track_id → list[ChordEvent]."""
        results = {}

        for i, stem in enumerate(project.stems):
            # Only analyze melodic stems, skip drums
            if stem.name == "drums":
                continue
            logger.info(f"Chord detection: {stem.name}")
            try:
                chords = self._detect_chords(stem.audio_track.file_path)
                results[stem.audio_track.id] = chords

                # Update AnalysisResult
                if stem.audio_track.id in project.analysis:
                    project.analysis[stem.audio_track.id].chords = chords

                self._set_progress((i + 1) / len(project.stems))
            except Exception as e:
                logger.warning(f"Chord detection failed for {stem.name}: {e}")

        return results

    def _detect_chords(self, audio_path) -> list[ChordEvent]:
        import librosa

        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
        hop_length = 512

        # Compute chroma
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop_length)

        # Get beat frames for segmentation
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop_length)

        chords = []

        for b in range(len(beat_times)):
            start_frame = beat_frames[b]
            end_frame = beat_frames[b + 1] if b + 1 < len(beat_frames) else chroma.shape[1]

            # Average chroma over this beat
            segment = chroma[:, start_frame:end_frame]
            if segment.shape[1] == 0:
                continue
            chroma_mean = segment.mean(axis=1)

            # Match against templates
            best_chord = "N"
            best_score = -1

            for root in range(12):
                for quality, template in CHORD_TEMPLATES.items():
                    rotated_template = np.roll(template, root)
                    score = float(np.dot(chroma_mean, rotated_template))
                    if score > best_score:
                        best_score = score
                        chord_name = NOTE_NAMES[root]
                        if quality == "maj":
                            pass  # Just root note name
                        elif quality == "min":
                            chord_name += "m"
                        else:
                            chord_name += quality
                        best_chord = chord_name

            start_time = float(beat_times[b])
            end_time = float(beat_times[b + 1]) if b + 1 < len(beat_times) else start_time + 0.5

            chords.append(ChordEvent(
                start_time=start_time,
                end_time=end_time,
                chord=best_chord,
                confidence=min(best_score, 1.0),
            ))

        return chords
