"""Drum MIDI post-processing: quantization, GM mapping, layer separation."""

import logging
from pathlib import Path

import numpy as np

from beatforge.models.midi_clip import MIDIClip, MIDINote

logger = logging.getLogger(__name__)

# General MIDI drum mapping
GM_DRUM_MAP = {
    35: "kick",      # Acoustic Bass Drum
    36: "kick",      # Bass Drum 1
    37: "rimshot",   # Side Stick
    38: "snare",     # Acoustic Snare
    39: "clap",      # Hand Clap
    40: "snare",     # Electric Snare
    41: "tom",       # Low Floor Tom
    42: "hihat",     # Closed Hi Hat
    43: "tom",       # High Floor Tom
    44: "hihat",     # Pedal Hi-Hat
    45: "tom",       # Low Tom
    46: "hihat",     # Open Hi-Hat
    47: "tom",       # Low-Mid Tom
    48: "tom",       # Hi-Mid Tom
    49: "crash",     # Crash Cymbal 1
    50: "tom",       # High Tom
    51: "ride",      # Ride Cymbal 1
    52: "crash",     # Chinese Cymbal
    53: "ride",      # Ride Bell
    54: "tamb",      # Tambourine
    55: "crash",     # Splash Cymbal
    56: "cowbell",   # Cowbell
    57: "crash",     # Crash Cymbal 2
    58: "vibra",     # Vibraslap
    59: "ride",      # Ride Cymbal 2
}


class DrumMidiProcessor:
    """Post-process drum MIDI for cleaner patterns."""

    def __init__(self, quantize_resolution: int = 16):
        self.quantize_resolution = quantize_resolution

    def process(self, clip: MIDIClip, bpm: float) -> MIDIClip:
        """Full drum MIDI processing pipeline."""
        notes = clip.notes

        # 1. Map to GM drum notes
        notes = self._map_to_gm(notes)

        # 2. Remove duplicate hits (same pitch, very close in time)
        notes = self._remove_duplicates(notes, threshold=0.02)

        # 3. Quantize to grid
        notes = self._quantize(notes, bpm, self.quantize_resolution)

        # 4. Normalize velocities
        notes = self._normalize_velocities(notes)

        return MIDIClip.create(
            file_path=clip.file_path,
            source_stem_id=clip.source_stem_id,
            instrument_type="drums",
            tempo=bpm,
            notes=notes,
            duration=clip.duration,
        )

    def _map_to_gm(self, notes: list[MIDINote]) -> list[MIDINote]:
        """Map pitches to nearest GM drum note."""
        gm_pitches = sorted(GM_DRUM_MAP.keys())
        mapped = []
        for note in notes:
            closest = min(gm_pitches, key=lambda p: abs(p - note.pitch))
            mapped.append(MIDINote(
                pitch=closest,
                start_time=note.start_time,
                end_time=note.end_time,
                velocity=note.velocity,
                channel=9,  # GM drum channel
            ))
        return mapped

    def _remove_duplicates(self, notes: list[MIDINote], threshold: float) -> list[MIDINote]:
        """Remove duplicate hits on same pitch within threshold seconds."""
        if not notes:
            return notes

        sorted_notes = sorted(notes, key=lambda n: (n.pitch, n.start_time))
        result = [sorted_notes[0]]

        for note in sorted_notes[1:]:
            prev = result[-1]
            if note.pitch == prev.pitch and abs(note.start_time - prev.start_time) < threshold:
                # Keep the one with higher velocity
                if note.velocity > prev.velocity:
                    result[-1] = note
            else:
                result.append(note)

        return result

    def _quantize(self, notes: list[MIDINote], bpm: float, resolution: int) -> list[MIDINote]:
        """Quantize note start times to the nearest grid position."""
        if bpm <= 0:
            return notes

        beat_duration = 60.0 / bpm
        grid_size = beat_duration * (4 / resolution)

        quantized = []
        for note in notes:
            grid_pos = round(note.start_time / grid_size) * grid_size
            duration = note.end_time - note.start_time
            quantized.append(MIDINote(
                pitch=note.pitch,
                start_time=max(0, grid_pos),
                end_time=max(0, grid_pos + duration),
                velocity=note.velocity,
                channel=note.channel,
            ))
        return quantized

    def _normalize_velocities(self, notes: list[MIDINote]) -> list[MIDINote]:
        """Normalize velocities while preserving relative dynamics."""
        if not notes:
            return notes

        velocities = [n.velocity for n in notes]
        max_vel = max(velocities)
        min_vel = min(velocities)

        if max_vel == min_vel:
            return notes

        # Scale to 40-120 range
        normalized = []
        for note in notes:
            scaled = int(40 + (note.velocity - min_vel) / (max_vel - min_vel) * 80)
            normalized.append(MIDINote(
                pitch=note.pitch,
                start_time=note.start_time,
                end_time=note.end_time,
                velocity=max(1, min(127, scaled)),
                channel=note.channel,
            ))
        return normalized

    def separate_layers(self, clip: MIDIClip) -> dict[str, MIDIClip]:
        """Split drum clip into separate layers (kick, snare, hihat, etc.)."""
        layers: dict[str, list[MIDINote]] = {}

        for note in clip.notes:
            layer = GM_DRUM_MAP.get(note.pitch, "other")
            if layer not in layers:
                layers[layer] = []
            layers[layer].append(note)

        result = {}
        for layer_name, layer_notes in layers.items():
            result[layer_name] = MIDIClip.create(
                file_path=clip.file_path.parent / f"{clip.file_path.stem}_{layer_name}.mid",
                source_stem_id=clip.source_stem_id,
                instrument_type=f"drums_{layer_name}",
                tempo=clip.tempo,
                notes=layer_notes,
                duration=clip.duration,
            )

        return result
