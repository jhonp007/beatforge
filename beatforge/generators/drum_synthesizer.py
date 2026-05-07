"""High-quality drum synthesizer — procedural drum sound generation.

Generates realistic drum sounds from scratch (no samples needed):
- Kick: sine wave with pitch sweep + click transient
- Snare: sine body + filtered noise
- Hi-hat closed/open: bandpass-filtered noise with different decay
- Clap: multi-burst noise with short decay
- Tom: sine with pitch sweep, longer than kick
- Cymbal: filtered noise with long decay

Renders MIDI drum patterns to WAV with proper mixing.
"""

import logging
from pathlib import Path
import numpy as np
import pretty_midi
import soundfile as sf

logger = logging.getLogger(__name__)

SR = 44100  # Standard sample rate


class DrumSynthesizer:
    """Synthesize drum WAV from MIDI drum file using procedural sounds."""

    def render(self, midi_path: Path, output_path: Path) -> Path:
        """Render a MIDI drum file to WAV with synthesized drum sounds."""
        midi = pretty_midi.PrettyMIDI(str(midi_path))
        duration = midi.get_end_time()
        if duration < 0.5:
            raise ValueError("MIDI too short")
        total_samples = int(duration * SR) + SR
        mix = np.zeros(total_samples, dtype=np.float64)

        for inst in midi.instruments:
            for note in inst.notes:
                hit = self._generate_hit(note.pitch, note.velocity)
                start = int(note.start * SR)
                end = min(start + len(hit), total_samples)
                mix[start:end] += hit[:end - start]

        # Normalize
        peak = np.abs(mix).max()
        if peak > 0.01:
            mix = mix / peak * 0.90

        output_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_path), mix.astype(np.float32), SR)
        return output_path

    def _generate_hit(self, pitch: int, velocity: int) -> np.ndarray:
        """Generate a single drum hit based on GM drum mapping."""
        vel = max(20, min(127, velocity)) / 127.0
        category = self._categorize(pitch)
        fn = {
            "kick": self._kick,
            "snare": self._snare,
            "hihat_c": self._hihat_closed,
            "hihat_o": self._hihat_open,
            "clap": self._clap,
            "tom_l": lambda v: self._tom(80, v),
            "tom_m": lambda v: self._tom(120, v),
            "tom_h": lambda v: self._tom(160, v),
            "crash": self._crash,
            "ride": self._ride,
            "rim": self._rimshot,
            "cowbell": self._cowbell,
        }.get(category, self._kick)
        return fn(vel)

    def _categorize(self, pitch: int) -> str:
        """Map GM drum note to category."""
        if pitch in (35, 36):
            return "kick"
        if pitch in (38, 40):
            return "snare"
        if pitch == 42:
            return "hihat_c"
        if pitch in (44, 46):
            return "hihat_o"
        if pitch == 39:
            return "clap"
        if pitch == 41:
            return "tom_l"
        if pitch == 47:
            return "tom_m"
        if pitch == 48:
            return "tom_h"
        if pitch in (49, 57):
            return "crash"
        if pitch in (51, 53):
            return "ride"
        if pitch == 37:
            return "rim"
        if pitch == 56:
            return "cowbell"
        return "kick"

    # ---- Kick ----
    def _kick(self, vel: float) -> np.ndarray:
        dur = 0.25
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        # Pitch sweep: 150Hz -> 40Hz
        freq = 150 * np.exp(-t * 30) + 40
        phase = 2 * np.pi * np.cumsum(freq) / SR
        body = np.sin(phase) * np.exp(-t * 8) * vel
        # Click transient
        click = np.random.randn(min(int(SR * 0.005), len(t))) * 0.6 * vel
        click *= np.exp(-np.linspace(0, 5, len(click)))
        body[:len(click)] += click
        return body.astype(np.float32)

    # ---- Snare ----
    def _snare(self, vel: float) -> np.ndarray:
        dur = 0.2
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        body = np.sin(2 * np.pi * 200 * t) * np.exp(-t * 25) * 0.5 * vel
        noise = np.random.randn(len(t))
        b, a = _butter_bandpass(1000, 7000, SR)
        noise_f = _lfilter(b, a, noise)
        noise_f *= np.exp(-t * 20) * 0.7 * vel
        return (body + noise_f).astype(np.float32)

    # ---- Hi-hat closed ----
    def _hihat_closed(self, vel: float) -> np.ndarray:
        dur = 0.06
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        noise = np.random.randn(len(t))
        b, a = _butter_bandpass(4000, 16000, SR)
        filt = _lfilter(b, a, noise)
        filt *= np.exp(-t * 80) * 0.4 * vel
        return filt.astype(np.float32)

    # ---- Hi-hat open ----
    def _hihat_open(self, vel: float) -> np.ndarray:
        dur = 0.3
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        noise = np.random.randn(len(t))
        b, a = _butter_bandpass(4000, 16000, SR)
        filt = _lfilter(b, a, noise)
        filt *= np.exp(-t * 10) * 0.35 * vel
        return filt.astype(np.float32)

    # ---- Clap ----
    def _clap(self, vel: float) -> np.ndarray:
        dur = 0.2
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        env = np.exp(-t * 25) * vel
        noise = np.random.randn(len(t))
        b, a = _butter_bandpass(800, 8000, SR)
        filt = _lfilter(b, a, noise) * env
        # Multi-burst: 3 short bursts at the start
        burst_len = int(SR * 0.008)
        for i in range(3):
            start = int(SR * 0.005 * i)
            end = min(start + burst_len, len(filt))
            filt[start:end] *= 2.0
        filt *= 0.6
        return filt.astype(np.float32)

    # ---- Tom ----
    def _tom(self, freq_start: float, vel: float) -> np.ndarray:
        dur = 0.3
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        freq = freq_start * np.exp(-t * 12) + 60
        phase = 2 * np.pi * np.cumsum(freq) / SR
        return (np.sin(phase) * np.exp(-t * 10) * 0.6 * vel).astype(np.float32)

    # ---- Crash ----
    def _crash(self, vel: float) -> np.ndarray:
        dur = 1.0
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        noise = np.random.randn(len(t))
        b, a = _butter_bandpass(3000, 18000, SR)
        filt = _lfilter(b, a, noise)
        filt *= np.exp(-t * 2.5) * 0.3 * vel
        return filt.astype(np.float32)

    # ---- Ride ----
    def _ride(self, vel: float) -> np.ndarray:
        dur = 0.5
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        noise = np.random.randn(len(t))
        b, a = _butter_bandpass(5000, 18000, SR)
        filt = _lfilter(b, a, noise)
        filt *= np.exp(-t * 5) * 0.25 * vel
        return filt.astype(np.float32)

    # ---- Rimshot ----
    def _rimshot(self, vel: float) -> np.ndarray:
        dur = 0.05
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        tone = np.sin(2 * np.pi * 800 * t) * np.exp(-t * 100) * 0.7 * vel
        noise = np.random.randn(len(t)) * np.exp(-t * 100) * 0.3 * vel
        return (tone + noise).astype(np.float32)

    # ---- Cowbell ----
    def _cowbell(self, vel: float) -> np.ndarray:
        dur = 0.15
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        tone = (np.sin(2 * np.pi * 587 * t) + 0.5 * np.sin(2 * np.pi * 845 * t))
        tone *= np.exp(-t * 20) * 0.4 * vel
        return tone.astype(np.float32)


# ============================================================
# DSP helpers
# ============================================================

def _butter_bandpass(low: float, high: float, fs: int, order: int = 4):
    """Butterworth bandpass filter coefficients."""
    from scipy.signal import butter
    nyq = fs / 2.0
    low_n = max(low / nyq, 0.001)
    high_n = min(high / nyq, 0.999)
    if low_n >= high_n:
        low_n, high_n = 0.1, 0.9
    return butter(order, [low_n, high_n], btype='band')


def _lfilter(b, a, x):
    """Apply IIR filter."""
    from scipy.signal import lfilter as _lf
    return _lf(b, a, x)
