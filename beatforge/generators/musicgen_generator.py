"""MusicGen-based audio generation with fallback support.

Tries in order:
1. audiocraft (Meta's official library) — Python 3.10-3.11
2. transformers + torch (HuggingFace) — Python 3.10-3.13
3. Procedural fallback — always works
"""

import logging
from pathlib import Path
import uuid
import numpy as np

from beatforge.core.pipeline_step import PipelineStep
from beatforge.models.project_state import BeatForgeProject, GenerationRequest, GenerationResult
from beatforge.generators.style_prompt_builder import StylePromptBuilder

logger = logging.getLogger(__name__)

# ============================================================
# Backend detection
# ============================================================

def _detect_backend() -> str:
    """Detect which MusicGen backend is available."""
    try:
        import audiocraft
        return "audiocraft"
    except ImportError:
        pass

    try:
        import transformers
        import torch
        return "transformers"
    except ImportError:
        pass

    return "procedural"


BACKEND = None


def get_backend() -> str:
    global BACKEND
    if BACKEND is None:
        BACKEND = _detect_backend()
        logger.info(f"MusicGen backend: {BACKEND}")
    return BACKEND


# ============================================================
# Segment-based generation for long clips
# ============================================================

def split_into_segments(duration: float, segment_length: float = 10.0, overlap: float = 1.0) -> list[dict]:
    """Split a target duration into overlapping segments for generation."""
    segments = []
    pos = 0.0
    while pos < duration:
        seg_len = min(segment_length, duration - pos)
        if seg_len < 2.0:
            break
        segments.append({
            "start": pos,
            "duration": seg_len,
            "index": len(segments),
        })
        pos += segment_length - overlap
    return segments


def stitch_audio_segments(segment_files: list[Path], output_path: Path, crossfade_ms: int = 500) -> Path:
    """Stitch multiple WAV segments with crossfade."""
    import soundfile as sf

    if not segment_files:
        raise ValueError("No segments to stitch")

    all_audio = []
    sr = None

    for f in segment_files:
        data, sr = sf.read(str(f), dtype="float32")
        if data.ndim == 1:
            data = np.column_stack([data, data])
        all_audio.append(data)

    if len(all_audio) == 1:
        sf.write(str(output_path), all_audio[0], sr)
        return output_path

    # Crossfade stitch
    crossfade_samples = int(crossfade_ms * sr / 1000)
    result = all_audio[0]

    for i in range(1, len(all_audio)):
        next_seg = all_audio[i]
        cf = min(crossfade_samples, len(result), len(next_seg))

        if cf > 0:
            # Create crossfade
            fade_out = np.linspace(1, 0, cf).reshape(-1, 1)
            fade_in = np.linspace(0, 1, cf).reshape(-1, 1)

            # Apply crossfade
            result[-cf:] = result[-cf:] * fade_out + next_seg[:cf] * fade_in
            result = np.concatenate([result, next_seg[cf:]])
        else:
            result = np.concatenate([result, next_seg])

    # Normalize
    peak = np.abs(result).max()
    if peak > 0.95:
        result = result / peak * 0.95

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), result, sr)
    return output_path


# ============================================================
# MusicGen Generator
# ============================================================

class MusicGenGenerator(PipelineStep):
    """Generate audio using MusicGen (with automatic fallback)."""

    name = "generation"

    def __init__(
        self,
        model_size: str = "small",
        default_duration: float = 8.0,
        temperature: float = 1.0,
        top_k: int = 250,
        gpu_manager=None,
    ):
        super().__init__(gpu_manager)
        self.model_size = model_size
        self.default_duration = default_duration
        self.temperature = temperature
        self.top_k = top_k
        self.model = None
        self.prompt_builder = StylePromptBuilder()

    def validate_input(self, project: BeatForgeProject) -> bool:
        return True

    def execute(self, project: BeatForgeProject) -> list[GenerationResult]:
        """Generate drum, bass, and melody elements."""
        output_dir = project.output_dir / "generated"
        output_dir.mkdir(parents=True, exist_ok=True)

        results = []
        gen_types = [("drums", "drums"), ("bass", "bass"), ("melody", "melody")]

        for i, (gen_type, label) in enumerate(gen_types):
            logger.info(f"Generating {gen_type}...")
            try:
                result = self.generate_long_audio(
                    prompt="",  # Will be built from style
                    gen_type=gen_type,
                    bpm=project.bpm,
                    key=project.key,
                    duration=self.default_duration,
                    output_dir=output_dir,
                )
                results.append(result)
                self._set_progress((i + 1) / len(gen_types))
            except Exception as e:
                logger.warning(f"Failed to generate {gen_type}: {e}")

        return results

    def generate_long_audio(
        self,
        prompt: str,
        gen_type: str,
        bpm: float,
        key: str,
        duration: float,
        output_dir: Path,
        style: str = "brazilian_funk",
        reference_audio: Path | None = None,
    ) -> GenerationResult:
        """Generate audio of any duration (handles segmentation automatically)."""

        if not prompt:
            request = GenerationRequest.create(
                type=gen_type, prompt="", bpm=bpm, key=key,
                duration=duration, style_tags=[style],
            )
            prompt = self.prompt_builder.build(request)

        backend = get_backend()

        if duration <= 12.0:
            # Short enough for single generation
            audio_path = self._generate_single(prompt, duration, output_dir, gen_type, reference_audio)
        else:
            # Long audio: segment and stitch
            audio_path = self._generate_segmented(prompt, duration, output_dir, gen_type, reference_audio)

        return GenerationResult(
            request_id=str(uuid.uuid4()),
            audio_path=audio_path,
            metadata={
                "type": gen_type,
                "prompt": prompt,
                "bpm": bpm,
                "key": key,
                "duration": duration,
                "backend": backend,
                "reference_used": reference_audio is not None,
            },
        )

    def generate_single(self, request: GenerationRequest, output_dir: Path) -> GenerationResult:
        """Generate a single element from a GenerationRequest."""
        return self.generate_long_audio(
            prompt=request.prompt,
            gen_type=request.type,
            bpm=request.bpm,
            key=request.key,
            duration=request.duration,
            output_dir=output_dir,
        )

    def generate_from_midi(
        self,
        midi_path: Path,
        gen_type: str,
        bpm: float,
        key: str,
        duration: float,
        output_dir: Path,
        preset_name: str | None = None,
        variation_strength: float = 0.5,
    ) -> GenerationResult:
        """Generate audio by re-synthesizing MIDI with new instrument sounds.

        This is the CORE "洗稿" strategy:
        1. Take extracted MIDI (exact musical DNA from reference)
        2. Generate a variation (preserves groove, adds freshness)
        3. Synthesize with DIFFERENT instrument sounds (new sonic identity)

        Result: same notes/rhythm/groove, completely different sound.
        """
        from beatforge.generators.midi_variation_engine import MidiVariationEngine
        from beatforge.generators.midi_synthesizer import MidiSynthesizer

        output_dir.mkdir(parents=True, exist_ok=True)

        # Step 1: Generate MIDI variation
        var_engine = MidiVariationEngine()
        variation_paths = var_engine.generate_variation(
            original_midi_path=midi_path,
            output_dir=output_dir,
            track_type=gen_type,
            key=key,
            bpm=bpm,
            variation_strength=variation_strength,
            num_variations=1,
        )

        if not variation_paths:
            raise RuntimeError("MIDI variation generation failed")

        variation_midi = variation_paths[0]

        # Step 2: Synthesize with new instrument sound
        synth = MidiSynthesizer()
        audio_path = output_dir / f"{gen_type}_resynth_{uuid.uuid4().hex[:8]}.wav"
        synth.render(
            midi_path=variation_midi,
            output_path=audio_path,
            track_type=gen_type,
            preset_name=preset_name,
        )

        backend = get_synth_backend_name()
        return GenerationResult(
            request_id=str(uuid.uuid4()),
            audio_path=audio_path,
            midi_path=variation_midi,
            metadata={
                "type": gen_type,
                "strategy": "midi_resynthesis",
                "preset": preset_name or "default",
                "variation_strength": variation_strength,
                "source_midi": str(midi_path),
                "synth_backend": backend,
                "bpm": bpm,
                "key": key,
                "duration": duration,
            },
        )

    def _generate_single(
        self, prompt: str, duration: float, output_dir: Path,
        gen_type: str, reference_audio: Path | None = None,
    ) -> Path:
        """Generate a single audio clip."""
        backend = get_backend()

        if backend == "audiocraft":
            return self._gen_audiocraft(prompt, duration, output_dir, gen_type, reference_audio)
        elif backend == "transformers":
            return self._gen_transformers(prompt, duration, output_dir, gen_type, reference_audio)
        else:
            return self._gen_procedural(prompt, duration, output_dir, gen_type)

    def _generate_segmented(
        self, prompt: str, duration: float, output_dir: Path,
        gen_type: str, reference_audio: Path | None = None,
    ) -> Path:
        """Generate long audio by segmenting and stitching."""
        segments = split_into_segments(duration, segment_length=10.0, overlap=1.0)
        logger.info(f"Generating {duration:.1f}s audio in {len(segments)} segments")

        segment_files = []
        for seg in segments:
            # Add segment context to prompt
            seg_prompt = f"{prompt} (segment {seg['index']+1} of {len(segments)}, starting at {seg['start']:.1f}s)"
            try:
                seg_path = self._generate_single(
                    seg_prompt, seg["duration"], output_dir,
                    gen_type, reference_audio,
                )
                segment_files.append(seg_path)
            except Exception as e:
                logger.warning(f"Segment {seg['index']+1} failed: {e}")

        if not segment_files:
            raise RuntimeError("All segments failed to generate")

        # Stitch with crossfade
        output_path = output_dir / f"{gen_type}_{uuid.uuid4().hex[:8]}.wav"
        return stitch_audio_segments(segment_files, output_path, crossfade_ms=500)

    # ============================================================
    # Backend: audiocraft
    # ============================================================

    def _gen_audiocraft(self, prompt, duration, output_dir, gen_type, ref_audio=None):
        """Generate using Meta's audiocraft."""
        import torch
        import torchaudio
        from audiocraft.models import MusicGen

        if self.model is None:
            logger.info(f"Loading audiocraft MusicGen-{self.model_size}...")
            self.model = MusicGen.get_pretrained(f"facebook/musicgen-{self.model_size}")

        self.model.set_generation_params(
            duration=min(duration, 30.0),
            top_k=self.top_k,
            temperature=self.temperature,
        )

        if ref_audio:
            # Use melody-conditioned generation
            wav_ref, sr = torchaudio.load(str(ref_audio))
            wav = self.model.generate_with_chroma([prompt], [wav_ref], sr)
        else:
            wav = self.model.generate([prompt])

        audio = wav[0].cpu()
        peak = audio.abs().max()
        if peak > 0:
            audio = audio / peak * 0.95

        output_path = output_dir / f"{gen_type}_{uuid.uuid4().hex[:8]}.wav"
        torchaudio.save(str(output_path), audio, self.model.sample_rate)
        return output_path

    # ============================================================
    # Backend: transformers (HuggingFace)
    # ============================================================

    def _gen_transformers(self, prompt, duration, output_dir, gen_type, ref_audio=None):
        """Generate using HuggingFace transformers."""
        import torch
        from transformers import MusicgenForConditionalGeneration, AutoProcessor

        if self.model is None:
            model_name = f"facebook/musicgen-{self.model_size}"
            logger.info(f"Loading transformers MusicGen: {model_name}...")
            self.processor = AutoProcessor.from_pretrained(model_name)
            self.model = MusicgenForConditionalGeneration.from_pretrained(model_name)
            self._hf_sr = self.model.config.audio_encoder.sampling_rate

        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = self.model.to(device)

        inputs = self.processor(
            text=[prompt],
            padding=True,
            return_tensors="pt",
        ).to(device)

        max_new_tokens = min(int(duration * 50), 1500)  # ~50 tokens per second, cap at 30s

        with torch.no_grad():
            audio_values = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=True,
                temperature=self.temperature,
                top_k=self.top_k,
            )

        audio = audio_values[0].cpu().float()
        if audio.dim() == 2:
            audio = audio.squeeze(0)
        peak = audio.abs().max()
        if peak > 0:
            audio = audio / peak * 0.95

        output_path = output_dir / f"{gen_type}_{uuid.uuid4().hex[:8]}.wav"

        import soundfile as sf
        sf.write(str(output_path), audio.numpy(), self._hf_sr)
        return output_path

    # ============================================================
    # Backend: procedural fallback (always works)
    # ============================================================

    def _gen_procedural(self, prompt, duration, output_dir, gen_type):
        """Procedural audio generation — no ML dependencies needed."""
        sr = 44100
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)

        if gen_type == "drums":
            audio = self._procedural_drums(t, sr, duration)
        elif gen_type == "bass":
            audio = self._procedural_bass(t, sr, duration)
        elif gen_type == "melody":
            audio = self._procedural_melody(t, sr, duration)
        elif gen_type == "chords":
            audio = self._procedural_chords(t, sr, duration)
        else:
            audio = self._procedural_bass(t, sr, duration)

        # Normalize
        peak = np.abs(audio).max()
        if peak > 0:
            audio = audio / peak * 0.95

        output_path = output_dir / f"{gen_type}_{uuid.uuid4().hex[:8]}.wav"
        import soundfile as sf
        sf.write(str(output_path), audio, sr)
        logger.info(f"Procedural {gen_type} generated: {output_path}")
        return output_path

    def _procedural_drums(self, t, sr, duration):
        """Generate procedural drum pattern."""
        audio = np.zeros(len(t))
        bpm = 130
        beat_dur = 60.0 / bpm
        sixteenth = beat_dur / 4

        pos = 0.0
        while pos < duration:
            for step in range(16):
                time = pos + step * sixteenth
                if time >= duration:
                    break
                idx = int(time * sr)
                if idx >= len(audio):
                    break

                # Kick on 0, 8
                if step in (0, 8):
                    kick = self._make_kick(sr, 0.15)
                    end = min(idx + len(kick), len(audio))
                    audio[idx:end] += kick[:end-idx] * 0.8

                # Snare on 4, 12
                if step in (4, 12):
                    snare = self._make_noise_burst(sr, 0.1)
                    end = min(idx + len(snare), len(audio))
                    audio[idx:end] += snare[:end-idx] * 0.6

                # HiHat on even steps
                if step % 2 == 0:
                    hh = self._make_noise_burst(sr, 0.03)
                    end = min(idx + len(hh), len(audio))
                    audio[idx:end] += hh[:end-idx] * 0.3

            pos += beat_dur
        return audio

    def _procedural_bass(self, t, sr, duration):
        """Generate procedural bass pattern."""
        audio = np.zeros(len(t))
        bpm = 130
        beat_dur = 60.0 / bpm

        # Bass notes (A minor pentatonic)
        notes = [55, 55, 65.41, 55, 73.42, 55, 65.41, 55]  # A1, A1, C2, A1, D2, A1, C2, A1

        pos = 0.0
        note_idx = 0
        while pos < duration:
            freq = notes[note_idx % len(notes)]
            note_dur = beat_dur * 0.8
            idx = int(pos * sr)
            end_idx = min(int((pos + note_dur) * sr), len(t))

            note_t = t[idx:end_idx] - t[idx]
            # 808-style bass: sine + distortion
            note_audio = np.sin(2 * np.pi * freq * note_t)
            # Add harmonics for grit
            note_audio += 0.3 * np.sin(2 * np.pi * freq * 2 * note_t)
            # Envelope
            env = np.exp(-note_t * 5)
            note_audio *= env * 0.7

            audio[idx:end_idx] += note_audio
            pos += beat_dur
            note_idx += 1

        return audio

    def _procedural_melody(self, t, sr, duration):
        """Generate procedural melody."""
        audio = np.zeros(len(t))
        bpm = 130
        beat_dur = 60.0 / bpm

        # A minor pentatonic melody
        notes = [440, 523.25, 587.33, 659.25, 783.99, 659.25, 587.33, 523.25]

        pos = 0.0
        note_idx = 0
        while pos < duration:
            freq = notes[note_idx % len(notes)]
            note_dur = beat_dur * 0.5
            idx = int(pos * sr)
            end_idx = min(int((pos + note_dur) * sr), len(t))

            note_t = t[idx:end_idx] - t[idx]
            note_audio = 0.4 * np.sin(2 * np.pi * freq * note_t)
            # Saw-like texture
            note_audio += 0.15 * np.sin(2 * np.pi * freq * 2 * note_t)
            # Envelope
            env = np.exp(-note_t * 8)
            note_audio *= env

            audio[idx:end_idx] += note_audio
            pos += beat_dur * 0.5
            note_idx += 1

        return audio

    def _procedural_chords(self, t, sr, duration):
        """Generate procedural chords."""
        audio = np.zeros(len(t))
        bpm = 130
        bar_dur = 60.0 / bpm * 4

        # Am - F - C - G progression
        chord_freqs = [
            [220, 261.63, 329.63],   # Am
            [174.61, 220, 261.63],   # F
            [261.63, 329.63, 392],   # C
            [196, 246.94, 293.66],   # G
        ]

        pos = 0.0
        chord_idx = 0
        while pos < duration:
            freqs = chord_freqs[chord_idx % len(chord_freqs)]
            idx = int(pos * sr)
            end_idx = min(int((pos + bar_dur * 0.9) * sr), len(t))

            note_t = t[idx:end_idx] - t[idx]
            chord_audio = np.zeros(len(note_t))
            for freq in freqs:
                chord_audio += 0.15 * np.sin(2 * np.pi * freq * note_t)
                chord_audio += 0.05 * np.sin(2 * np.pi * freq * 2 * note_t)
            # Envelope
            env = np.exp(-note_t * 0.5)
            chord_audio *= env

            audio[idx:end_idx] += chord_audio
            pos += bar_dur
            chord_idx += 1

        return audio

    def _make_kick(self, sr, duration):
        """Synthesize a kick drum."""
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        freq = 150 * np.exp(-t * 30) + 40
        phase = 2 * np.pi * np.cumsum(freq) / sr
        kick = np.sin(phase) * np.exp(-t * 8)
        return kick.astype(np.float32)

    def _make_noise_burst(self, sr, duration):
        """Synthesize a noise burst (snare/hat)."""
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        noise = np.random.randn(len(t))
        env = np.exp(-t * 40)
        return (noise * env).astype(np.float32)


def get_synth_backend_name() -> str:
    """Get the name of the MIDI synth backend."""
    try:
        from beatforge.generators.midi_synthesizer import get_synth_backend
        return get_synth_backend()
    except Exception:
        return "unknown"
