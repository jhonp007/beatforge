"""MIDI quantization utilities."""

import logging
from beatforge.models.midi_clip import MIDIClip, MIDINote

logger = logging.getLogger(__name__)


class MidiQuantizer:
    """Quantize MIDI notes to musical grid."""

    RESOLUTIONS = {
        "1/4": 4,
        "1/8": 8,
        "1/16": 16,
        "1/32": 32,
        "triplet_1/8": 12,
        "triplet_1/16": 24,
    }

    def quantize(
        self,
        clip: MIDIClip,
        bpm: float,
        resolution: str = "1/16",
        strength: float = 1.0,
        swing: float = 0.0,
    ) -> MIDIClip:
        """
        Quantize MIDI clip.

        Args:
            clip: Input MIDI clip
            bpm: Tempo
            resolution: Grid resolution (e.g. "1/16")
            strength: Quantization strength (0.0=none, 1.0=full)
            swing: Swing amount (0.0=straight, 1.0=full triplet swing)
        """
        if bpm <= 0:
            return clip

        res = self.RESOLUTIONS.get(resolution, 16)
        beat_duration = 60.0 / bpm
        grid_size = beat_duration * (4 / res)

        quantized_notes = []
        for note in clip.notes:
            # Calculate grid position
            grid_pos = round(note.start_time / grid_size) * grid_size

            # Apply strength
            new_start = note.start_time + (grid_pos - note.start_time) * strength

            # Apply swing to off-beat notes
            if swing > 0:
                beat_pos = (new_start % beat_duration) / beat_duration
                if 0.25 < beat_pos < 0.75:  # Off-beat
                    new_start += grid_size * swing * 0.33

            duration = note.end_time - note.start_time
            quantized_notes.append(MIDINote(
                pitch=note.pitch,
                start_time=max(0, new_start),
                end_time=max(0, new_start + duration),
                velocity=note.velocity,
                channel=note.channel,
            ))

        return MIDIClip.create(
            file_path=clip.file_path,
            source_stem_id=clip.source_stem_id,
            instrument_type=clip.instrument_type,
            tempo=bpm,
            notes=quantized_notes,
            duration=clip.duration,
        )
