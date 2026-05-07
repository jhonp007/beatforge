"""MIDI-to-audio synthesizer — render MIDI to WAV with new instrument sounds.

This is the core of the "MIDI re-synthesis" strategy:
1. Extract MIDI from reference track (already done by MidiExtractor)
2. Generate MIDI variations (MidiVariationEngine)
3. Render MIDI to WAV with DIFFERENT instrument sounds (this module)
4. Result: same musical DNA, completely different sound

Tries in order:
1. FluidSynth (via midi2audio) — professional quality, needs FluidSynth binary
2. Pure Python synth — basic but always works
"""

import logging
from pathlib import Path
import uuid
import numpy as np
import pretty_midi
import soundfile as sf

logger = logging.getLogger(__name__)

SR = 44100


# ============================================================
# Backend detection
# ============================================================

def _detect_synth_backend() -> str:
    """Detect which synthesis backend is available."""
    try:
        from midi2audio import FluidSynth
        fs = FluidSynth()
        return "fluidsynth"
    except Exception:
        pass

    try:
        import pyfluidsynth
        return "pretty_midi"
    except ImportError:
        pass

    return "procedural"


SYNTH_BACKEND = None


def get_synth_backend() -> str:
    global SYNTH_BACKEND
    if SYNTH_BACKEND is None:
        SYNTH_BACKEND = _detect_synth_backend()
        logger.info(f"MIDI synth backend: {SYNTH_BACKEND}")
    return SYNTH_BACKEND


# ============================================================
# Soundfont management
# ============================================================

# Built-in instrument presets for pretty_midi and procedural backends
PIANO_PRESETS = {
    "piano": 0, "bright_piano": 1, "electric_piano": 4,
    "harpsichord": 6, "clavinet": 7,
}

BASS_PRESETS = {
    "acoustic_bass": 32, "fingered_bass": 33, "picked_bass": 34,
    "fretless_bass": 35, "slap_bass": 36, "synth_bass_1": 38,
    "synth_bass_2": 39,
}

LEAD_PRESETS = {
    "violin": 40, "viola": 41, "cello": 42, "strings": 48,
    "synth_strings_1": 50, "synth_strings_2": 51,
    "saw_wave": 81, "square_wave": 80, "calliope": 82,
    "chiff": 83, "charang": 84, "voice": 85,
}

PAD_PRESETS = {
    "new_age": 88, "warm_pad": 89, "polysynth": 90,
    "choir": 91, "bowed_pad": 92, "metallic_pad": 93,
    "halo_pad": 94, "sweep_pad": 95,
}

# Map track type to default program
DEFAULT_PROGRAMS = {
    "drums": 0,  # Drums use channel 10 (GM), program doesn't matter
    "bass": 33,  # Fingered bass
    "melody": 81,  # Saw wave lead
    "chords": 89,  # Warm pad
}

# Alternative presets for "different sound" strategy
ALT_PROGRAMS = {
    "bass": {
        "deep_sub": 39,      # Synth bass 2
        "acid": 38,          # Synth bass 1
        "acoustic": 32,      # Acoustic bass
        "fretless": 35,      # Fretless bass
        "slap": 36,          # Slap bass
    },
    "melody": {
        "square": 80,        # Square wave
        "saw": 81,           # Saw wave
        "calliope": 82,      # Calliope
        "chiff": 83,         # Chiff lead
        "voice": 85,         # Voice lead
        "violin": 40,        # Violin
        "synth_strings": 50, # Synth strings
    },
    "chords": {
        "warm": 89,          # Warm pad
        "polysynth": 90,     # Polysynth
        "choir": 91,         # Choir pad
        "bowed": 92,         # Bowed pad
        "halo": 94,          # Halo pad
        "strings": 48,       # Strings ensemble
        "piano": 0,          # Piano
    },
}


# ============================================================
# Main synthesizer
# ============================================================

class MidiSynthesizer:
    """Render MIDI to WAV with different instrument sounds."""

    def __init__(self, soundfont_path: str | None = None):
        self.soundfont_path = soundfont_path

    def render(
        self,
        midi_path: Path,
        output_path: Path,
        program: int | None = None,
        track_type: str = "melody",
        preset_name: str | None = None,
    ) -> Path:
        """Render a MIDI file to WAV.

        Args:
            midi_path: Input MIDI file
            output_path: Output WAV file path
            program: GM program number (0-127), overrides preset
            track_type: "drums", "bass", "melody", "chords"
            preset_name: Named preset (e.g., "acid", "warm"), overrides default

        Returns:
            Path to the generated WAV file
        """
        # Resolve program number
        if program is None:
            if preset_name and track_type in ALT_PROGRAMS:
                program = ALT_PROGRAMS[track_type].get(preset_name)
            if program is None:
                program = DEFAULT_PROGRAMS.get(track_type, 0)

        backend = get_synth_backend()

        if backend == "fluidsynth":
            return self._render_fluidsynth(midi_path, output_path, program)
        elif backend == "pretty_midi":
            return self._render_pretty_midi(midi_path, output_path, program, track_type)
        else:
            return self._render_procedural(midi_path, output_path, program, track_type)

    def render_with_preset(
        self,
        midi_path: Path,
        output_path: Path,
        track_type: str,
        preset_name: str,
    ) -> Path:
        """Render with a named preset."""
        return self.render(
            midi_path, output_path,
            track_type=track_type, preset_name=preset_name,
        )

    def list_presets(self, track_type: str) -> dict[str, int]:
        """List available presets for a track type."""
        return ALT_PROGRAMS.get(track_type, {})

    # ============================================================
    # FluidSynth backend (best quality)
    # ============================================================

    def _render_fluidsynth(self, midi_path, output_path, program):
        """Render using FluidSynth via midi2audio."""
        from midi2audio import FluidSynth

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # If we need a custom program, modify the MIDI first
        midi = pretty_midi.PrettyMIDI(str(midi_path))
        for inst in midi.instruments:
            if not inst.is_drum:
                inst.program = program

        temp_midi = output_path.parent / f"_temp_{uuid.uuid4().hex[:8]}.mid"
        midi.write(str(temp_midi))

        try:
            fs = FluidSynth(sample_rate=SR)
            fs.midi_to_audio(str(temp_midi), str(output_path))
        finally:
            temp_midi.unlink(missing_ok=True)

        logger.info(f"FluidSynth render: {output_path}")
        return output_path

    # ============================================================
    # pretty_midi backend (built-in synthesis)
    # ============================================================

    def _render_pretty_midi(self, midi_path, output_path, program, track_type):
        """Render using pretty_midi's built-in synthesizer."""
        midi = pretty_midi.PrettyMIDI(str(midi_path))

        # Set instrument programs
        for inst in midi.instruments:
            if not inst.is_drum:
                inst.program = program

        # Synthesize
        audio = midi.fluidsynth(fs=SR)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)

        # Normalize
        peak = np.abs(audio).max()
        if peak > 0.01:
            audio = audio / peak * 0.90

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), audio.astype(np.float32), SR)
        logger.info(f"pretty_midi synth: {output_path}")
        return output_path

    # ============================================================
    # Procedural backend (always works)
    # ============================================================

    def _render_procedural(self, midi_path, output_path, program, track_type):
        """Render using procedural synthesis (no external dependencies)."""
        midi = pretty_midi.PrettyMIDI(str(midi_path))
        duration = midi.get_end_time()
        if duration < 0.5:
            raise ValueError("MIDI too short")

        total = int(duration * SR) + SR
        mix = np.zeros(total, dtype=np.float64)

        for inst in midi.instruments:
            if inst.is_drum:
                continue
            for note in inst.notes:
                wave = self._procedural_note(
                    note.pitch, note.velocity, note.end - note.start,
                    program, track_type,
                )
                start = int(note.start * SR)
                end = min(start + len(wave), total)
                mix[start:end] += wave[:end - start]

        # Normalize
        peak = np.abs(mix).max()
        if peak > 0.01:
            mix = mix / peak * 0.90

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), mix.astype(np.float32), SR)
        logger.info(f"Procedural synth: {output_path}")
        return output_path

    def _procedural_note(
        self, pitch: int, velocity: int, note_dur: float,
        program: int, track_type: str,
    ) -> np.ndarray:
        """Generate a single note using procedural synthesis."""
        freq = 440.0 * (2.0 ** ((pitch - 69) / 12.0))
        vel = max(20, min(127, velocity)) / 127.0
        dur = min(note_dur * 1.1, 2.0)  # Slight overlap, cap at 2s
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)

        if track_type == "bass":
            return self._synth_bass(t, freq, vel)
        elif track_type == "melody":
            return self._synth_lead(t, freq, vel, program)
        elif track_type == "chords":
            return self._synth_pad(t, freq, vel)
        else:
            return self._synth_lead(t, freq, vel, program)

    def _synth_bass(self, t, freq, vel):
        """808-style bass: sine + harmonics + envelope."""
        wave = np.sin(2 * np.pi * freq * t)
        wave += 0.3 * np.sin(2 * np.pi * freq * 2 * t)  # 2nd harmonic
        wave += 0.1 * np.sin(2 * np.pi * freq * 3 * t)  # 3rd harmonic
        env = np.exp(-t * 3) * vel
        env[env < 0.001] = 0
        return (wave * env).astype(np.float32)

    def _synth_lead(self, t, freq, vel, program):
        """Lead synth: saw/square + filter envelope."""
        if program in (80,):  # Square wave
            wave = np.sign(np.sin(2 * np.pi * freq * t))
        elif program in (40, 41, 42):  # Strings
            wave = np.sin(2 * np.pi * freq * t)
            wave += 0.5 * np.sin(2 * np.pi * freq * 2 * t)
            wave += 0.25 * np.sin(2 * np.pi * freq * 3 * t)
        else:  # Saw wave (default)
            wave = 2 * (t * freq - np.floor(0.5 + t * freq))  # Sawtooth
            # Anti-alias
            if len(wave) > 10:
                from scipy.signal import savgol_filter
                wave = savgol_filter(wave, min(11, len(wave) // 2 * 2 + 1), 3)

        # ADSR envelope
        attack = min(0.02, len(t) / SR * 0.1)
        release = min(0.1, len(t) / SR * 0.3)
        env = np.ones(len(t)) * vel
        attack_samps = int(attack * SR)
        release_samps = int(release * SR)
        if attack_samps > 0 and attack_samps < len(env):
            env[:attack_samps] *= np.linspace(0, 1, attack_samps)
        if release_samps > 0 and release_samps < len(env):
            env[-release_samps:] *= np.linspace(1, 0, release_samps)

        return (wave * env).astype(np.float32)

    def _synth_pad(self, t, freq, vel):
        """Warm pad: detuned sines + slow attack."""
        wave = 0.3 * np.sin(2 * np.pi * freq * t)
        wave += 0.2 * np.sin(2 * np.pi * (freq * 1.003) * t)  # Slight detune
        wave += 0.15 * np.sin(2 * np.pi * freq * 2 * t)
        wave += 0.1 * np.sin(2 * np.pi * (freq * 2.002) * t)

        # Slow attack, long release
        attack = min(0.3, len(t) / SR * 0.3)
        release = min(0.5, len(t) / SR * 0.4)
        env = np.ones(len(t)) * vel
        attack_samps = int(attack * SR)
        release_samps = int(release * SR)
        if attack_samps > 0 and attack_samps < len(env):
            env[:attack_samps] *= np.linspace(0, 1, attack_samps)
        if release_samps > 0 and release_samps < len(env):
            env[-release_samps:] *= np.linspace(1, 0, release_samps)

        return (wave * env).astype(np.float32)
