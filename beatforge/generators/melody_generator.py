"""Melody and harmony generation."""

import logging
from pathlib import Path
import uuid

import numpy as np

from beatforge.models.midi_clip import MIDIClip, MIDINote
from beatforge.models.analysis_result import AnalysisResult

logger = logging.getLogger(__name__)

# Scale intervals
SCALE_INTERVALS = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
}

NOTE_TO_MIDI = {"C": 60, "C#": 61, "D": 62, "D#": 63, "E": 64, "F": 65, "F#": 66, "G": 67, "G#": 68, "A": 69, "A#": 70, "B": 71}


class MelodyGenerator:
    """Generate melodies and chord progressions in a given key."""

    def generate_melody(
        self,
        key: str = "Am",
        scale: str = "minor",
        bpm: float = 130,
        duration: float = 8.0,
        octave: int = 4,
    ) -> MIDIClip:
        """Generate a random melody in the given key/scale."""
        beat_duration = 60.0 / bpm
        root_note = NOTE_TO_MIDI.get(key.replace("m", ""), 60)
        if "m" in key and scale == "major":
            scale = "minor"

        intervals = SCALE_INTERVALS.get(scale, SCALE_INTERVALS["minor"])
        scale_notes = [root_note + (octave - 4) * 12 + i for i in intervals]
        # Add upper octave notes
        scale_notes += [n + 12 for n in scale_notes]

        notes = []
        current_time = 0.0

        while current_time < duration:
            # Rhythm: mix of 8th and 16th notes
            rhythm_choices = [beat_duration / 2, beat_duration / 4, beat_duration]
            rhythm_weights = [0.4, 0.3, 0.3]
            note_duration = np.random.choice(rhythm_choices, p=rhythm_weights)

            # Note selection: prefer stepwise motion
            pitch = int(np.random.choice(scale_notes))
            velocity = int(np.random.randint(70, 110))

            notes.append(MIDINote(
                pitch=max(0, min(127, pitch)),
                start_time=current_time,
                end_time=current_time + note_duration * 0.8,
                velocity=velocity,
                channel=0,
            ))

            current_time += note_duration

        midi_path = Path(f"melody_{uuid.uuid4().hex[:8]}.mid")

        return MIDIClip.create(
            file_path=midi_path,
            source_stem_id="generated",
            instrument_type="melody",
            tempo=bpm,
            notes=notes,
            duration=duration,
        )

    def generate_chord_progression(
        self,
        key: str = "Am",
        scale: str = "minor",
        bpm: float = 130,
        duration: float = 8.0,
        octave: int = 3,
    ) -> MIDIClip:
        """Generate a chord progression."""
        beat_duration = 60.0 / bpm
        bar_duration = beat_duration * 4

        # Common progressions in minor
        progressions_minor = [
            [0, 3, 4, 4],  # i - iv - v - v
            [0, 5, 3, 4],  # i - VI - iv - v
            [0, 3, 0, 4],  # i - iv - i - v
            [3, 4, 0, 0],  # iv - v - i - i
        ]

        progression = progressions_minor[np.random.randint(len(progressions_minor))]
        root_note = NOTE_TO_MIDI.get(key.replace("m", ""), 60)
        intervals = SCALE_INTERVALS.get(scale, SCALE_INTERVALS["minor"])

        notes = []
        current_time = 0.0

        while current_time < duration:
            for degree in progression:
                if current_time >= duration:
                    break

                chord_root = root_note + (octave - 4) * 12 + intervals[degree]
                # Build triad
                third = chord_root + intervals[(degree + 2) % len(intervals)]
                fifth = chord_root + intervals[(degree + 4) % len(intervals)]

                for pitch in [chord_root, third, fifth]:
                    notes.append(MIDINote(
                        pitch=max(0, min(127, pitch)),
                        start_time=current_time,
                        end_time=current_time + bar_duration * 0.9,
                        velocity=int(np.random.randint(60, 90)),
                        channel=0,
                    ))

                current_time += bar_duration

        midi_path = Path(f"chords_{uuid.uuid4().hex[:8]}.mid")

        return MIDIClip.create(
            file_path=midi_path,
            source_stem_id="generated",
            instrument_type="chords",
            tempo=bpm,
            notes=notes,
            duration=duration,
        )
