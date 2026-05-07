"""MIDI extraction from audio stems using basic-pitch."""

import logging
import uuid
from pathlib import Path

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.midi_clip import MIDIClip, MIDINote
from beatforge.exceptions import ExtractionError

logger = logging.getLogger(__name__)


class MidiExtractor(PipelineStep):
    """Extract MIDI from separated audio stems using basic-pitch."""

    name = "extraction"

    def __init__(self, confidence_threshold: float = 0.5, gpu_manager=None):
        super().__init__(gpu_manager)
        self.confidence_threshold = confidence_threshold

    def validate_input(self, project: BeatForgeProject) -> bool:
        if not project.stems:
            logger.error("No stems available for MIDI extraction")
            return False
        return True

    def execute(self, project: BeatForgeProject) -> list[MIDIClip]:
        """Extract MIDI from each stem."""
        output_dir = project.output_dir / "midi"
        output_dir.mkdir(parents=True, exist_ok=True)

        clips = []
        for i, stem in enumerate(project.stems):
            logger.info(f"Extracting MIDI from: {stem.name}")
            try:
                clip = self._extract(stem, output_dir, project.bpm)
                if clip:
                    clips.append(clip)
                self._set_progress((i + 1) / len(project.stems))
            except Exception as e:
                logger.warning(f"MIDI extraction failed for {stem.name}: {e}")

        return clips

    def _extract(self, stem, output_dir: Path, bpm: float) -> MIDIClip | None:
        from basic_pitch.inference import predict
        import pretty_midi

        audio_path = str(stem.audio_track.file_path)
        model_output, midi_data, note_events = predict(audio_path)

        # Filter low-confidence notes
        filtered_notes = []
        for note in note_events:
            if note[2] >= self.confidence_threshold:  # confidence
                filtered_notes.append(MIDINote(
                    pitch=int(note[0]),
                    start_time=float(note[1]),
                    end_time=float(note[1] + note[3]),
                    velocity=int(note[4] * 127),
                    channel=0,
                ))

        if not filtered_notes:
            logger.warning(f"No notes extracted from {stem.name}")
            return None

        # Determine instrument type
        instrument_type = self._guess_instrument_type(stem.name)

        # Save MIDI file
        midi_path = output_dir / f"{stem.name}.mid"
        pm = pretty_midi.PrettyMIDI(initial_tempo=bpm if bpm > 0 else 120)
        instrument = pretty_midi.Instrument(
            program=0 if instrument_type != "drums" else 0,
            is_drum=(instrument_type == "drums"),
            name=stem.name,
        )

        for note in filtered_notes:
            pm_note = pretty_midi.Note(
                velocity=max(1, min(127, note.velocity)),
                pitch=max(0, min(127, note.pitch)),
                start=max(0, note.start_time),
                end=max(note.start_time + 0.01, note.end_time),
            )
            instrument.notes.append(pm_note)

        pm.instruments.append(instrument)
        pm.write(str(midi_path))

        duration = max(n.end_time for n in filtered_notes) if filtered_notes else 0

        logger.info(f"  Saved {len(filtered_notes)} notes → {midi_path}")

        return MIDIClip.create(
            file_path=midi_path,
            source_stem_id=stem.id,
            instrument_type=instrument_type,
            tempo=bpm if bpm > 0 else 120,
            notes=filtered_notes,
            duration=duration,
        )

    def _guess_instrument_type(self, stem_name: str) -> str:
        mapping = {
            "drums": "drums",
            "bass": "bass",
            "vocals": "melody",
            "guitar": "melody",
            "piano": "chords",
            "other": "melody",
        }
        return mapping.get(stem_name, "melody")
