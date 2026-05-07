"""MIDI Variation Engine — generate musical variations from extracted MIDI.

Core strategy: take the EXACT musical DNA from the reference track and create
stylistically consistent variations that sound fresh but keep the groove.

Variation techniques:
- Drum: velocity humanization, timing jitter, pattern thinning/fill, layer swap
- Bass: scale-constrained transposition, rhythm shift, groove humanization
- Melody: scale-constrained note substitution, contour preservation, rhythm variation
- Chord: voicing change, substitution (relative minor/major), rhythm variation
"""

import logging
import uuid
from pathlib import Path
from dataclasses import dataclass, field

import numpy as np
import pretty_midi

logger = logging.getLogger(__name__)

# Scale definitions: root -> intervals (semitones from root)
SCALE_INTERVALS = {
    "major":     [0, 2, 4, 5, 7, 9, 11],
    "minor":     [0, 2, 3, 5, 7, 8, 10],
    "dorian":    [0, 2, 3, 5, 7, 9, 10],
    "mixolydian":[0, 2, 4, 5, 7, 9, 10],
    "penta_min": [0, 3, 5, 7, 10],
    "penta_maj": [0, 2, 4, 7, 9],
    "phrygian":  [0, 1, 3, 5, 7, 8, 10],
    "locrian":   [0, 1, 3, 5, 6, 8, 10],
}

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Common chord progressions (as scale degree indices)
CHORD_PROGRESSIONS = {
    "minor": [
        [0, 2, 4],  # i
        [3, 5, 0],  # iv
        [4, 6, 1],  # V
        [5, 0, 2],  # VI
    ],
    "major": [
        [0, 2, 4],  # I
        [3, 5, 0],  # IV
        [4, 6, 1],  # V
        [5, 0, 2],  # vi
    ],
}


@dataclass
class VariationConfig:
    """Configuration for MIDI variation generation."""
    # Velocity humanization
    velocity_range: tuple = (0.8, 1.2)   # Multiply velocity by random factor in this range
    velocity_jitter: int = 10             # Add random +/- jitter to velocity

    # Timing humanization
    timing_jitter_ms: float = 15.0        # Max timing shift in milliseconds

    # Note variation
    note_swap_prob: float = 0.2           # Probability of swapping a note to another scale tone
    note_octave_shift_prob: float = 0.05  # Probability of octave shift
    note_skip_prob: float = 0.05          # Probability of skipping a note (rest)

    # Drum-specific
    drum_fill_prob: float = 0.08          # Probability of adding a fill hit
    drum_layer_swap_prob: float = 0.15    # Probability of swapping to a related drum sound

    # Chord-specific
    chord_voicing_change_prob: float = 0.3  # Probability of changing chord voicing

    # Global
    variation_strength: float = 0.5       # 0.0 = minimal, 1.0 = maximum variation


class MidiVariationEngine:
    """Generate MIDI variations that preserve the musical DNA of the original."""

    def __init__(self, config: VariationConfig | None = None):
        self.config = config or VariationConfig()

    def generate_variation(
        self,
        original_midi_path: Path,
        output_dir: Path,
        track_type: str = "auto",
        key: str = "Am",
        bpm: float = 130.0,
        variation_strength: float = 0.5,
        num_variations: int = 1,
    ) -> list[Path]:
        """Generate MIDI variations from an original MIDI file.

        Args:
            original_midi_path: Path to the source MIDI file
            output_dir: Directory to save generated variations
            track_type: "drums", "bass", "melody", "chords", or "auto"
            key: Musical key (e.g., "Am", "C", "F#m")
            bpm: Tempo for timing calculations
            variation_strength: 0.0-1.0, how much to vary
            num_variations: Number of variations to generate

        Returns:
            List of paths to generated MIDI variation files
        """
        self.config.variation_strength = variation_strength
        output_dir.mkdir(parents=True, exist_ok=True)

        midi = pretty_midi.PrettyMIDI(str(original_midi_path))

        if track_type == "auto":
            track_type = self._detect_track_type(midi)

        scale_notes = self._get_scale_notes(key)
        results = []

        for i in range(num_variations):
            if track_type == "drums":
                varied = self._vary_drums(midi, bpm)
            elif track_type == "bass":
                varied = self._vary_melodic(midi, bpm, scale_notes, is_bass=True)
            elif track_type == "melody":
                varied = self._vary_melodic(midi, bpm, scale_notes, is_bass=False)
            elif track_type == "chords":
                varied = self._vary_chords(midi, bpm, scale_notes)
            else:
                varied = self._vary_melodic(midi, bpm, scale_notes, is_bass=False)

            out_path = output_dir / f"variation_{track_type}_{uuid.uuid4().hex[:8]}.mid"
            varied.write(str(out_path))
            results.append(out_path)
            logger.info(f"Generated {track_type} variation: {out_path}")

        return results

    def _detect_track_type(self, midi: pretty_midi.PrettyMIDI) -> str:
        """Auto-detect track type from MIDI content."""
        for inst in midi.instruments:
            if inst.is_drum:
                return "drums"
            pitches = [n.pitch for n in inst.notes]
            if pitches:
                avg_pitch = np.mean(pitches)
                if avg_pitch < 55:
                    return "bass"
                if len(set(pitches)) > 12:
                    return "melody"
                return "chords"
        return "melody"

    def _get_scale_notes(self, key: str) -> list[int]:
        """Get MIDI note numbers for all octaves of a key's scale."""
        root, scale = self._parse_key(key)
        intervals = SCALE_INTERVALS.get(scale, SCALE_INTERVALS["minor"])
        notes = []
        for octave in range(0, 9):
            for interval in intervals:
                midi_note = root + octave * 12 + interval
                if 0 <= midi_note <= 127:
                    notes.append(midi_note)
        return sorted(set(notes))

    def _parse_key(self, key: str) -> tuple[int, str]:
        """Parse key string like 'Am', 'C', 'F#m' into (root_midi, scale_name)."""
        key = key.strip()

        # Detect scale
        if key.endswith("m") and not key.endswith("M"):
            scale = "minor"
            key = key[:-1]
        else:
            scale = "major"

        # Handle sharps/flats
        key = key.replace("b", "#")  # Normalize flats to enharmonic sharps
        for i, name in enumerate(NOTE_NAMES):
            if key.upper() == name.upper() or key == name:
                return (60 + i, scale)  # C4 = 60

        return (60, "minor")  # Default: C minor

    # ============================================================
    # Drum variation
    # ============================================================

    def _vary_drums(self, midi: pretty_midi.PrettyMIDI, bpm: float) -> pretty_midi.PrettyMIDI:
        """Generate a drum variation preserving groove."""
        strength = self.config.variation_strength
        out = pretty_midi.PrettyMIDI(initial_tempo=bpm)

        for inst in midi.instruments:
            new_inst = pretty_midi.Instrument(
                program=inst.program, is_drum=True, name=inst.name
            )

            for note in inst.notes:
                # Velocity humanization
                vel = self._humanize_velocity(note.velocity, strength * 0.3)

                # Timing jitter
                start = self._jitter_time(note.start, bpm, strength * 0.2)
                end = note.end + (start - note.start)

                # Layer swap (e.g., snare -> rimshot)
                pitch = note.pitch
                if np.random.random() < self.config.drum_layer_swap_prob * strength:
                    pitch = self._swap_drum_layer(pitch)

                # Skip some hits (pattern thinning)
                if np.random.random() < self.config.note_skip_prob * strength:
                    continue

                new_inst.notes.append(pretty_midi.Note(
                    velocity=vel, pitch=pitch, start=start, end=end
                ))

            # Add fill hits
            duration = midi.get_end_time()
            if np.random.random() < self.config.drum_fill_prob * strength * 2:
                self._add_drum_fill(new_inst, duration, bpm, strength)

            out.instruments.append(new_inst)

        return out

    def _swap_drum_layer(self, pitch: int) -> int:
        """Swap to a related drum sound."""
        swaps = {
            36: [35],          # Kick -> acoustic kick
            38: [37, 40],      # Snare -> rimshot, electronic snare
            42: [44],          # Closed HH -> pedal HH
            46: [42],          # Open HH -> closed HH
            49: [57],          # Crash -> ride cymbal 2
            51: [53],          # Ride -> bell
        }
        options = swaps.get(pitch, [])
        return np.random.choice(options) if options else pitch

    def _add_drum_fill(self, inst, duration: float, bpm: float, strength: float):
        """Add a short drum fill at the end of a bar."""
        beat_dur = 60.0 / bpm
        bar_dur = beat_dur * 4
        # Place fill in the last beat of the last complete bar
        bars = int(duration / bar_dur)
        if bars < 2:
            return
        fill_start = (bars - 1) * bar_dur + beat_dur * 3

        pitches = [38, 36, 42]  # Snare, kick, hihat
        for i in range(4):
            t = fill_start + i * beat_dur / 4
            p = pitches[i % len(pitches)]
            vel = int(80 + 40 * strength * np.random.random())
            inst.notes.append(pretty_midi.Note(
                velocity=min(127, vel), pitch=p,
                start=t, end=t + beat_dur / 8
            ))

    # ============================================================
    # Melodic variation (bass + melody)
    # ============================================================

    def _vary_melodic(
        self, midi: pretty_midi.PrettyMIDI, bpm: float,
        scale_notes: list[int], is_bass: bool = False,
    ) -> pretty_midi.PrettyMIDI:
        """Generate a melodic variation preserving contour and groove."""
        strength = self.config.variation_strength
        out = pretty_midi.PrettyMIDI(initial_tempo=bpm)

        for inst in midi.instruments:
            if inst.is_drum:
                continue
            new_inst = pretty_midi.Instrument(
                program=inst.program, is_drum=False, name=inst.name
            )
            notes = sorted(inst.notes, key=lambda n: n.start)

            for i, note in enumerate(notes):
                pitch = note.pitch
                vel = note.velocity
                start = note.start
                end = note.end

                # Note swap (within scale, preserving contour)
                if np.random.random() < self.config.note_swap_prob * strength:
                    pitch = self._swap_note_in_scale(
                        pitch, scale_notes, notes, i, is_bass
                    )

                # Octave shift
                if np.random.random() < self.config.note_octave_shift_prob * strength:
                    shift = np.random.choice([-12, 12])
                    if 0 <= pitch + shift <= 127:
                        pitch += shift

                # Velocity humanization
                vel = self._humanize_velocity(vel, strength * 0.3)

                # Timing jitter
                start = self._jitter_time(start, bpm, strength * 0.15)
                end = note.end + (start - note.start)

                # Skip (rest)
                if np.random.random() < self.config.note_skip_prob * strength * 0.5:
                    continue

                new_inst.notes.append(pretty_midi.Note(
                    velocity=vel, pitch=pitch, start=start, end=end
                ))

            out.instruments.append(new_inst)

        return out

    def _swap_note_in_scale(
        self, pitch: int, scale_notes: list[int],
        all_notes: list, index: int, is_bass: bool,
    ) -> int:
        """Swap a note to another scale tone, considering melodic contour."""
        # Find nearest scale notes
        distances = [(abs(n - pitch), n) for n in scale_notes]
        distances.sort()

        # For bass: prefer nearby scale tones (within 4 semitones)
        # For melody: prefer stepwise motion (within 3 semitones)
        max_interval = 3 if not is_bass else 5
        candidates = [n for d, n in distances if 0 < d <= max_interval]

        if not candidates:
            return pitch

        # Preserve contour: if next note is higher, prefer moving up
        if index < len(all_notes) - 1:
            next_pitch = all_notes[index + 1].pitch
            direction = 1 if next_pitch > pitch else -1
            # Prefer candidates that continue the direction
            directed = [n for n in candidates if (n - pitch) * direction > 0]
            if directed:
                candidates = directed

        return int(np.random.choice(candidates))

    # ============================================================
    # Chord variation
    # ============================================================

    def _vary_chords(
        self, midi: pretty_midi.PrettyMIDI, bpm: float,
        scale_notes: list[int],
    ) -> pretty_midi.PrettyMIDI:
        """Generate chord variation with voicing changes."""
        strength = self.config.variation_strength
        out = pretty_midi.PrettyMIDI(initial_tempo=bpm)

        for inst in midi.instruments:
            if inst.is_drum:
                continue
            new_inst = pretty_midi.Instrument(
                program=inst.program, is_drum=False, name=inst.name
            )

            # Group notes by start time (chords)
            chords = self._group_into_chords(inst.notes)

            for chord_notes in chords:
                if np.random.random() < self.config.chord_voicing_change_prob * strength:
                    chord_notes = self._change_voicing(chord_notes, scale_notes)

                for note in chord_notes:
                    vel = self._humanize_velocity(note.velocity, strength * 0.3)
                    start = self._jitter_time(note.start, bpm, strength * 0.1)
                    end = note.end + (start - note.start)

                    new_inst.notes.append(pretty_midi.Note(
                        velocity=vel, pitch=note.pitch, start=start, end=end
                    ))

            out.instruments.append(new_inst)

        return out

    def _group_into_chords(self, notes: list) -> list[list]:
        """Group notes that start at approximately the same time."""
        if not notes:
            return []
        sorted_notes = sorted(notes, key=lambda n: n.start)
        chords = []
        current = [sorted_notes[0]]
        for note in sorted_notes[1:]:
            if abs(note.start - current[0].start) < 0.05:
                current.append(note)
            else:
                chords.append(current)
                current = [note]
        chords.append(current)
        return chords

    def _change_voicing(self, chord_notes: list, scale_notes: list[int]) -> list:
        """Change chord voicing (invert, spread, add octave)."""
        if len(chord_notes) < 2:
            return chord_notes
        result = []
        for note in chord_notes:
            new_pitch = note.pitch
            r = np.random.random()
            if r < 0.3:
                # Invert: move lowest note up an octave
                if note == chord_notes[0]:
                    new_pitch = min(127, note.pitch + 12)
            elif r < 0.5:
                # Spread: move inner voices up an octave
                if note != chord_notes[0] and note != chord_notes[-1]:
                    new_pitch = min(127, note.pitch + 12)
            result.append(pretty_midi.Note(
                velocity=note.velocity, pitch=new_pitch,
                start=note.start, end=note.end
            ))
        return result

    # ============================================================
    # Helpers
    # ============================================================

    def _humanize_velocity(self, vel: int, strength: float) -> int:
        """Add human-like velocity variation."""
        jitter = int(self.config.velocity_jitter * strength * (np.random.random() * 2 - 1))
        return max(20, min(127, vel + jitter))

    def _jitter_time(self, t: float, bpm: float, strength: float) -> float:
        """Add human-like timing variation."""
        max_jitter = self.config.timing_jitter_ms * strength / 1000.0
        jitter = np.random.uniform(-max_jitter, max_jitter)
        return max(0.0, t + jitter)
