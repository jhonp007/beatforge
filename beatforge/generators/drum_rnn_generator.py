"""Drum pattern generation using Magenta DrumRNN (with fallback)."""

import logging
from pathlib import Path
import uuid

import numpy as np

from beatforge.models.midi_clip import MIDIClip, MIDINote
from beatforge.exceptions import GenerationError

logger = logging.getLogger(__name__)


class DrumRNNGenerator:
    """Generate drum patterns. Uses Magenta DrumRNN if available, otherwise procedural generation."""

    def __init__(self, temperature: float = 1.1):
        self.temperature = temperature
        self._model = None
        self._use_magenta = False

    def _try_load_magenta(self):
        """Try to load Magenta DrumRNN."""
        if self._model is not None:
            return
        try:
            from magenta.models.drums_rnn import drums_rnn_sequence_generator
            from magenta.music import DEFAULT_DRUM_TYPE

            self._model = drums_rnn_sequence_generator
            self._use_magenta = True
            logger.info("Magenta DrumRNN loaded")
        except ImportError:
            logger.info("Magenta not available, using procedural drum generation")
            self._use_magenta = False

    def generate(
        self,
        bpm: float,
        duration: float = 8.0,
        style: str = "brazilian_funk",
        output_path: Path | None = None,
    ) -> MIDIClip:
        """Generate a drum pattern."""
        self._try_load_magenta()

        if self._use_magenta:
            return self._generate_magenta(bpm, duration, output_path)
        else:
            return self._generate_procedural(bpm, duration, style, output_path)

    def generate_variation(self, original: MIDIClip, variation_amount: float = 0.3) -> MIDIClip:
        """Generate a variation of an existing drum pattern."""
        new_notes = []
        beat_duration = 60.0 / original.tempo if original.tempo > 0 else 0.5

        for note in original.notes:
            # Randomly modify some notes
            if np.random.random() < variation_amount:
                # Shift timing slightly
                time_shift = np.random.uniform(-0.05, 0.05)
                new_start = max(0, note.start_time + time_shift)

                # Modify velocity
                vel_change = int(np.random.randint(-20, 20))
                new_velocity = max(1, min(127, note.velocity + vel_change))

                new_notes.append(MIDINote(
                    pitch=note.pitch,
                    start_time=new_start,
                    end_time=new_start + (note.end_time - note.start_time),
                    velocity=new_velocity,
                    channel=note.channel,
                ))
            else:
                new_notes.append(note)

        # Add some new hits randomly
        if np.random.random() < variation_amount:
            random_pitch = np.random.choice([36, 38, 42, 46])
            random_time = np.random.uniform(0, original.duration - 0.1)
            new_notes.append(MIDINote(
                pitch=int(random_pitch),
                start_time=random_time,
                end_time=random_time + 0.1,
                velocity=int(np.random.randint(60, 100)),
                channel=9,
            ))

        return MIDIClip.create(
            file_path=original.file_path.parent / f"variation_{uuid.uuid4().hex[:8]}.mid",
            source_stem_id=original.source_stem_id,
            instrument_type="drums",
            tempo=original.tempo,
            notes=new_notes,
            duration=original.duration,
        )

    def _generate_magenta(self, bpm: float, duration: float, output_path: Path | None) -> MIDIClip:
        """Generate using Magenta DrumRNN."""
        # Placeholder — Magenta integration would go here
        logger.info("Magenta generation not yet implemented, falling back to procedural")
        return self._generate_procedural(bpm, duration, "brazilian_funk", output_path)

    def _generate_procedural(
        self,
        bpm: float,
        duration: float,
        style: str,
        output_path: Path | None,
    ) -> MIDIClip:
        """Procedurally generate drum patterns based on style."""
        beat_duration = 60.0 / bpm if bpm > 0 else 0.5
        sixteenth = beat_duration / 4

        patterns = self._get_style_pattern(style)
        notes = []
        current_time = 0.0

        while current_time < duration:
            for step, (pitch, velocity) in enumerate(patterns):
                time = current_time + step * sixteenth
                if time >= duration:
                    break
                if velocity > 0:
                    notes.append(MIDINote(
                        pitch=pitch,
                        start_time=time,
                        end_time=time + sixteenth * 0.8,
                        velocity=velocity,
                        channel=9,
                    ))
            current_time += beat_duration  # One bar = 4 beats

        midi_path = output_path / f"drums_{uuid.uuid4().hex[:8]}.mid" if output_path else Path(f"drums_generated.mid")

        return MIDIClip.create(
            file_path=midi_path,
            source_stem_id="generated",
            instrument_type="drums",
            tempo=bpm,
            notes=notes,
            duration=duration,
        )

    def _get_style_pattern(self, style: str) -> list[tuple[int, int]]:
        """Get a 16-step drum pattern for the given style. (pitch, velocity) pairs."""
        # 16-step pattern (16th notes per bar)
        # 0 = rest, velocity > 0 = hit

        patterns = {
            "brazilian_funk": [
                # Kick (36)      Snare (38)     HiHat (42)     patterns interleaved
                # Step: 1  2  3  4  5  6  7  8  9  10 11 12 13 14 15 16
                # Kick
                (36, 100), (36, 0), (36, 0), (36, 0),
                (36, 80), (36, 0), (36, 0), (36, 60),
                (36, 100), (36, 0), (36, 0), (36, 0),
                (36, 90), (36, 0), (36, 70), (36, 0),
            ],
            "phonk": [
                (36, 100), (36, 0), (36, 0), (36, 0),
                (36, 90), (36, 0), (36, 0), (36, 0),
                (36, 100), (36, 0), (36, 0), (36, 0),
                (36, 80), (36, 0), (36, 0), (36, 70),
            ],
            "hard_bass": [
                (36, 127), (36, 0), (36, 0), (36, 0),
                (36, 127), (36, 0), (36, 0), (36, 0),
                (36, 127), (36, 0), (36, 0), (36, 0),
                (36, 127), (36, 0), (36, 0), (36, 0),
            ],
        }

        base_pattern = patterns.get(style, patterns["brazilian_funk"])

        # Overlay snare and hihat
        full_pattern = []
        for step in range(16):
            kick_pitch, kick_vel = base_pattern[step]

            # Snare on 4 and 12
            snare_vel = 100 if step in (4, 12) else 0

            # HiHat on every other step
            hihat_vel = 70 if step % 2 == 0 else 0

            if kick_vel > 0:
                full_pattern.append((36, kick_vel))
            elif snare_vel > 0:
                full_pattern.append((38, snare_vel))
            elif hihat_vel > 0:
                full_pattern.append((42, hihat_vel))
            else:
                full_pattern.append((0, 0))

        return full_pattern
