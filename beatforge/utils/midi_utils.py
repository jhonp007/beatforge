"""MIDI utility functions."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class MidiUtils:
    """MIDI file utilities."""

    NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

    @staticmethod
    def note_to_name(midi_note: int) -> str:
        """Convert MIDI note number to name (e.g., 60 -> 'C4')."""
        octave = (midi_note // 12) - 1
        note = MidiUtils.NOTE_NAMES[midi_note % 12]
        return f"{note}{octave}"

    @staticmethod
    def name_to_midi(note_name: str) -> int:
        """Convert note name to MIDI number (e.g., 'C4' -> 60)."""
        import re
        match = re.match(r"([A-G]#?)(\d+)", note_name)
        if not match:
            return 60
        note, octave = match.groups()
        idx = MidiUtils.NOTE_NAMES.index(note)
        return idx + (int(octave) + 1) * 12

    @staticmethod
    def merge_clips(clips: list, output_path: Path):
        """Merge multiple MIDIClips into a single MIDI file."""
        import pretty_midi

        pm = pretty_midi.PrettyMIDI(initial_tempo=clips[0].tempo if clips else 120)

        for clip in clips:
            instrument = pretty_midi.Instrument(
                program=0,
                is_drum=(clip.instrument_type == "drums"),
                name=clip.instrument_type,
            )
            for note in clip.notes:
                pm_note = pretty_midi.Note(
                    velocity=max(1, min(127, note.velocity)),
                    pitch=max(0, min(127, note.pitch)),
                    start=max(0, note.start_time),
                    end=max(note.start_time + 0.01, note.end_time),
                )
                instrument.notes.append(pm_note)
            pm.instruments.append(instrument)

        pm.write(str(output_path))
        logger.info(f"Merged MIDI saved: {output_path}")
