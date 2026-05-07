"""FastAPI web server for BeatForge."""

import asyncio
import json
import logging
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from beatforge.config import get_config
from beatforge.models.audio_track import AudioTrack
from beatforge.models.project_state import BeatForgeProject

logger = logging.getLogger(__name__)

app = FastAPI(title="BeatForge", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files
static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# In-memory project store
projects: dict[str, BeatForgeProject] = {}

# WebSocket connections for progress updates
ws_connections: dict[str, WebSocket] = {}


@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the main UI page."""
    html_path = static_dir / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.post("/api/upload")
async def upload_audio(file: UploadFile = File(...)):
    """Upload an audio file and create a project."""
    config = get_config()
    upload_dir = config.output_dir / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Save uploaded file
    file_path = upload_dir / file.filename
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Create project
    project = BeatForgeProject.create(
        name=Path(file_path).stem,
        output_dir=config.output_dir / Path(file_path).stem,
    )

    try:
        project.reference_track = AudioTrack.from_file(file_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid audio file: {e}")

    projects[project.id] = project

    # Check for cached stems
    cache_info = _check_stem_cache(project)

    return {
        "project_id": project.id,
        "filename": file.filename,
        "duration": project.reference_track.duration,
        "sample_rate": project.reference_track.sample_rate,
        "channels": project.reference_track.channels,
        "has_cached_stems": cache_info is not None,
        "cached_stems": cache_info,
    }


def _create_fallback_midi(project: BeatForgeProject):
    """Create MIDI clips from audio stems using onset detection (fallback)."""
    import pretty_midi

    output_dir = project.output_dir / "midi"
    output_dir.mkdir(parents=True, exist_ok=True)

    clips = []
    for stem in project.stems:
        try:
            audio_path = str(stem.audio_track.file_path)
            instrument_type = _guess_instrument_type(stem.name)

            # Use librosa for onset detection
            try:
                import librosa
                y, sr = librosa.load(audio_path, sr=22050)
                onset_frames = librosa.onset.onset_detect(y=y, sr=sr, backtrack=True)
                onset_times = librosa.frames_to_time(onset_frames, sr=sr)
            except Exception:
                # If librosa fails, create a simple beat-grid MIDI
                duration = stem.audio_track.duration
                beat_dur = 60.0 / max(project.bpm, 120)
                onset_times = [i * beat_dur for i in range(int(duration / beat_dur))]

            if len(onset_times) == 0:
                continue

            # Build MIDI
            pm = pretty_midi.PrettyMIDI(initial_tempo=max(project.bpm, 120))
            inst = pretty_midi.Instrument(
                program=0,
                is_drum=(instrument_type == "drums"),
                name=stem.name,
            )

            # Assign drum pitches based on position in beat
            beat_dur = 60.0 / max(project.bpm, 120)
            for t in onset_times:
                if instrument_type == "drums":
                    # Classify: position within beat determines drum type
                    beat_pos = (t % beat_dur) / beat_dur
                    if beat_pos < 0.15 or beat_pos > 0.85:
                        pitch = 36  # Kick
                        vel = 100
                    elif 0.35 < beat_pos < 0.65:
                        pitch = 38  # Snare
                        vel = 90
                    else:
                        pitch = 42  # Hihat
                        vel = 70
                elif instrument_type == "bass":
                    pitch = 45  # A2
                    vel = 90
                else:
                    pitch = 69  # A4
                    vel = 80

                inst.notes.append(pretty_midi.Note(
                    velocity=vel, pitch=pitch,
                    start=max(0, t), end=t + 0.1,
                ))

            pm.instruments.append(inst)
            midi_path = output_dir / f"{stem.name}_fallback.mid"
            pm.write(str(midi_path))

            from beatforge.models.midi_clip import MIDIClip, MIDINote
            clip = MIDIClip.create(
                file_path=midi_path,
                source_stem_id=stem.id,
                instrument_type=instrument_type,
                tempo=max(project.bpm, 120),
                notes=[
                    MIDINote(pitch=n.pitch, start_time=n.start, end_time=n.end,
                             velocity=n.velocity, channel=0)
                    for n in inst.notes
                ],
                duration=stem.audio_track.duration,
            )
            clips.append(clip)
            logger.info(f"Fallback MIDI for {stem.name}: {len(inst.notes)} notes")

        except Exception as e:
            logger.warning(f"Fallback MIDI failed for {stem.name}: {e}")

    project.midi_clips.extend(clips)
    project.update_modified()


def _guess_instrument_type(stem_name: str) -> str:
    mapping = {"drums": "drums", "bass": "bass", "vocals": "melody",
               "guitar": "melody", "piano": "chords", "other": "melody"}
    return mapping.get(stem_name, "melody")


def _check_stem_cache(project: BeatForgeProject) -> dict | None:
    """Check if there are cached stems for this project."""
    stems_dir = project.output_dir / "stems"
    manifest_path = stems_dir / "manifest.json"

    if not manifest_path.exists():
        return None

    try:
        import json
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Verify all stem files exist
        stems = manifest.get("stems", {})
        for name, info in stems.items():
            if not Path(info["path"]).exists():
                return None
        return manifest
    except Exception:
        return None


def _save_stem_cache(project: BeatForgeProject):
    """Save stem manifest for future reuse."""
    import json

    stems_dir = project.output_dir / "stems"
    manifest_path = stems_dir / "manifest.json"

    manifest = {
        "source_file": str(project.reference_track.file_path) if project.reference_track else None,
        "bpm": project.bpm,
        "key": project.key,
        "stems": {
            stem.name: {
                "path": str(stem.audio_track.file_path),
                "duration": stem.audio_track.duration,
            }
            for stem in project.stems
        },
    }

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Saved stem cache: {manifest_path}")


@app.post("/api/project/{project_id}/load-cached-stems")
async def load_cached_stems(project_id: str):
    """Load previously separated stems from cache."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    cache = _check_stem_cache(project)
    if not cache:
        raise HTTPException(status_code=404, detail="No cached stems found")

    from beatforge.models.audio_track import AudioTrack

    stems = []
    for name, info in cache.get("stems", {}).items():
        try:
            track = AudioTrack.from_file(Path(info["path"]))
            from beatforge.models.stem import Stem
            stem = Stem(
                id=str(uuid.uuid4()),
                name=name,
                audio_track=track,
                source_track_id=project.id,
                volume_db=0.0,
            )
            stems.append(stem)
        except Exception as e:
            logger.warning(f"Failed to load cached stem {name}: {e}")

    project.stems = stems
    project.bpm = cache.get("bpm", project.bpm)
    project.key = cache.get("key", project.key)
    project.update_modified()

    return {
        "status": "loaded",
        "stems": [{"name": s.name, "duration": s.audio_track.duration} for s in stems],
        "bpm": project.bpm,
        "key": project.key,
    }


@app.get("/api/project/{project_id}")
async def get_project(project_id: str):
    """Get project status and results."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return {
        "id": project.id,
        "name": project.name,
        "bpm": project.bpm,
        "key": project.key,
        "stems": [
            {
                "name": s.name,
                "duration": s.audio_track.duration,
                "file": str(s.audio_track.file_path),
            }
            for s in project.stems
        ],
        "analysis": {
            tid: result.to_dict() for tid, result in project.analysis.items()
        },
        "midi_clips": [
            {
                "type": c.instrument_type,
                "notes": len(c.notes),
                "file": str(c.file_path),
            }
            for c in project.midi_clips
        ],
        "generated": [
            {
                "type": g.metadata.get("type", "unknown"),
                "file": str(g.audio_path) if g.audio_path else None,
            }
            for g in project.generated_elements
        ],
    }


@app.post("/api/project/{project_id}/separate")
async def separate_stems(project_id: str):
    """Run stem separation."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.analyzers.stem_separator import StemSeparator

    separator = StemSeparator()

    try:
        stems = await asyncio.get_event_loop().run_in_executor(
            None, separator.execute, project
        )
        project.stems = stems
        project.update_modified()

        # Save cache for future reuse
        _save_stem_cache(project)

        return {
            "status": "completed",
            "stems": [
                {"name": s.name, "duration": s.audio_track.duration}
                for s in stems
            ],
        }
    except Exception as e:
        logger.error(f"Separation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/project/{project_id}/analyze")
async def analyze_audio(project_id: str):
    """Run audio analysis."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.analyzers.audio_analyzer import AudioAnalyzer
    from beatforge.analyzers.spectral_analyzer import SpectralAnalyzer
    from beatforge.analyzers.chord_analyzer import ChordAnalyzer

    try:
        loop = asyncio.get_event_loop()

        # Audio analysis
        audio_analyzer = AudioAnalyzer()
        audio_results = await loop.run_in_executor(None, audio_analyzer.execute, project)
        project.analysis.update(audio_results)

        # Update project-level BPM/key
        for tid, result in audio_results.items():
            if result.bpm > 0:
                project.bpm = result.bpm
            if result.key:
                project.key = result.key
            break

        # Spectral analysis
        spectral_analyzer = SpectralAnalyzer()
        spectral_results = await loop.run_in_executor(None, spectral_analyzer.execute, project)

        # Chord analysis
        chord_analyzer = ChordAnalyzer()
        chord_results = await loop.run_in_executor(None, chord_analyzer.execute, project)

        project.update_modified()

        # Auto-run MIDI extraction if not already done
        if not project.midi_clips:
            try:
                from beatforge.extractors.midi_extractor import MidiExtractor
                extractor = MidiExtractor()
                clips = await loop.run_in_executor(None, extractor.execute, project)
                project.midi_clips = clips
                project.update_modified()
                logger.info(f"Auto-extracted {len(clips)} MIDI clips")
            except Exception as e:
                logger.warning(f"Auto MIDI extraction failed: {e}, creating fallback MIDI")
                # Fallback: create MIDI from onset detection
                _create_fallback_midi(project)

        return {
            "status": "completed",
            "bpm": project.bpm,
            "key": project.key,
            "analysis": {tid: r.to_dict() for tid, r in project.analysis.items()},
            "midi_clips": [
                {"type": c.instrument_type, "notes": len(c.notes)}
                for c in project.midi_clips
            ],
        }
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/project/{project_id}/extract")
async def extract_midi(project_id: str):
    """Run MIDI extraction."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.extractors.midi_extractor import MidiExtractor

    extractor = MidiExtractor()

    try:
        clips = await asyncio.get_event_loop().run_in_executor(
            None, extractor.execute, project
        )
        project.midi_clips = clips
        project.update_modified()

        return {
            "status": "completed",
            "clips": [
                {"type": c.instrument_type, "notes": len(c.notes)}
                for c in clips
            ],
        }
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/project/{project_id}/generate")
async def generate_element(
    project_id: str,
    gen_type: str = "drums",
    style: str = "brazilian_funk",
    bpm: int = 130,
    duration: float = 8.0,
    prompt: str = "",
    use_reference: bool = False,
    gen_mode: str = "midi_resynthesis",
    preset_name: str = "",
    variation_strength: float = 0.5,
):
    """Generate audio using different strategies.

    gen_mode:
    - "midi_resynthesis": MIDI variation + re-synth with new sounds (BEST for 洗稿)
    - "musicgen": Text-to-audio AI generation (creative, less precise)
    """
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    output_dir = project.output_dir / "generated"
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        loop = asyncio.get_event_loop()

        if gen_mode == "midi_resynthesis":
            # Find existing MIDI clip for this track type
            source_midi = None
            for clip in project.midi_clips:
                if clip.instrument_type == gen_type and clip.file_path.exists():
                    source_midi = clip.file_path
                    break

            if not source_midi:
                # Try fallback MIDI creation
                _create_fallback_midi(project)
                for clip in project.midi_clips:
                    if clip.instrument_type == gen_type and clip.file_path.exists():
                        source_midi = clip.file_path
                        break

            if not source_midi:
                logger.warning(f"No MIDI for {gen_type}, falling back to MusicGen")
                gen_mode = "musicgen"
            else:
                from beatforge.generators.musicgen_generator import MusicGenGenerator
                generator = MusicGenGenerator()

                result = await loop.run_in_executor(
                    None,
                    lambda: generator.generate_from_midi(
                        midi_path=source_midi,
                        gen_type=gen_type,
                        bpm=float(bpm),
                        key=project.key or "Am",
                        duration=duration,
                        output_dir=output_dir,
                        preset_name=preset_name or None,
                        variation_strength=variation_strength,
                    ),
                )

                project.generated_elements.append(result)
                project.update_modified()

                return {
                    "status": "completed",
                    "type": gen_type,
                    "file": result.audio_path.name if result.audio_path else None,
                    "midi_file": result.midi_path.name if result.midi_path else None,
                    "strategy": "midi_resynthesis",
                    "preset": result.metadata.get("preset", "default"),
                    "synth_backend": result.metadata.get("synth_backend", "unknown"),
                    "duration": duration,
                }

        # MusicGen fallback
        if gen_mode == "musicgen":
            from beatforge.generators.musicgen_generator import MusicGenGenerator

            ref_audio = None
            if use_reference and project.reference_track:
                ref_audio = project.reference_track.file_path

            generator = MusicGenGenerator(
                model_size=get_config().musicgen_model_size,
                default_duration=duration,
            )

            result = await loop.run_in_executor(
                None,
                lambda: generator.generate_long_audio(
                    prompt=prompt,
                    gen_type=gen_type,
                    bpm=float(bpm),
                    key=project.key or "Am",
                    duration=duration,
                    output_dir=output_dir,
                    style=style,
                    reference_audio=ref_audio,
                ),
            )

            project.generated_elements.append(result)
            project.update_modified()

            return {
                "status": "completed",
                "type": gen_type,
                "prompt": result.metadata.get("prompt", prompt),
                "file": result.audio_path.name if result.audio_path else None,
                "backend": result.metadata.get("backend", "unknown"),
                "strategy": "musicgen",
                "duration": duration,
                "reference_used": ref_audio is not None,
            }

    except Exception as e:
        logger.error(f"Generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/project/{project_id}/export")
async def export_project(project_id: str):
    """Export project to FL Studio format."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.assemblers.file_organizer import FileOrganizer
    from beatforge.assemblers.flp_builder import FLPBuilder

    try:
        # Organize files
        organizer = FileOrganizer()
        organizer.organize(project)

        # Try FLP builder
        builder = FLPBuilder()
        try:
            output = builder.execute(project)
        except Exception:
            output = builder.build_from_files(project)

        project.update_modified()

        return {
            "status": "completed",
            "output_dir": str(project.output_dir),
            "files": [str(f) for f in project.output_dir.rglob("*") if f.is_file()],
        }
    except Exception as e:
        logger.error(f"Export failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/project/{project_id}/full-pipeline")
async def run_full_pipeline(project_id: str):
    """Run the full pipeline."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    results = {}

    # Step 1: Separate
    sep_result = await separate_stems(project_id)
    results["separation"] = sep_result

    # Step 2: Analyze
    ana_result = await analyze_audio(project_id)
    results["analysis"] = ana_result

    # Step 3: Extract
    ext_result = await extract_midi(project_id)
    results["extraction"] = ext_result

    # Step 4: Export
    exp_result = await export_project(project_id)
    results["export"] = exp_result

    return {"status": "completed", "results": results}


@app.get("/api/project/{project_id}/audio/{stem_name}")
async def get_stem_audio(project_id: str, stem_name: str):
    """Serve a stem audio file for playback."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    for stem in project.stems:
        if stem.name == stem_name:
            return FileResponse(str(stem.audio_track.file_path), media_type="audio/wav")

    raise HTTPException(status_code=404, detail="Stem not found")


@app.get("/api/project/{project_id}/audio/generated/{filename}")
async def get_generated_audio(project_id: str, filename: str):
    """Serve a generated audio file for playback."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    file_path = project.output_dir / "generated" / filename
    if file_path.exists():
        return FileResponse(str(file_path), media_type="audio/wav")

    raise HTTPException(status_code=404, detail="File not found")


# ============================================================
# Drum Samples API
# ============================================================

# Default samples directory (user can configure)
DEFAULT_SAMPLES_DIR = Path(r"D:\musicFengLi\funk素材\SD - Shadow Brazilian Phonk\SD - Shadow Brazilian Phonk\Drum One Shots")


@app.get("/api/samples")
async def get_drum_samples(dir: str = ""):
    """Scan and return available drum samples."""
    from beatforge.generators.sample_drum_synthesizer import SampleDrumSynthesizer

    samples_dir = Path(dir) if dir else DEFAULT_SAMPLES_DIR
    if not samples_dir.exists():
        raise HTTPException(status_code=404, detail=f"Samples directory not found: {samples_dir}")

    synth = SampleDrumSynthesizer(samples_dir)
    bank = synth.scan_samples()

    return {
        "dir": str(samples_dir),
        "categories": bank.to_dict(),
    }


@app.post("/api/project/{project_id}/generate-with-samples")
async def generate_with_samples(
    project_id: str,
    gen_type: str = "drums",
    bpm: int = 130,
    variation_strength: float = 0.5,
    kick_sample: int = 0,
    snare_sample: int = 0,
    hihat_c_sample: int = 0,
    hihat_o_sample: int = 0,
    clap_sample: int = 0,
    cowbell_sample: int = 0,
    crash_sample: int = 0,
    perc_sample: int = 0,
    rim_sample: int = 0,
    snap_sample: int = 0,
    samples_dir: str = "",
):
    """Generate drums using real WAV samples + MIDI variation."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Find MIDI clip
    source_midi = None
    for clip in project.midi_clips:
        if clip.instrument_type == gen_type and clip.file_path.exists():
            source_midi = clip.file_path
            break

    if not source_midi:
        # Try to create fallback MIDI from audio stems
        _create_fallback_midi(project)
        for clip in project.midi_clips:
            if clip.instrument_type == gen_type and clip.file_path.exists():
                source_midi = clip.file_path
                break

    if not source_midi:
        raise HTTPException(status_code=400, detail=f"No MIDI found for {gen_type}. Make sure stems are separated first.")

    from beatforge.generators.midi_variation_engine import MidiVariationEngine
    from beatforge.generators.sample_drum_synthesizer import SampleDrumSynthesizer

    output_dir = project.output_dir / "generated"
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        loop = asyncio.get_event_loop()

        # Step 1: Generate MIDI variation
        var_engine = MidiVariationEngine()
        variation_paths = await loop.run_in_executor(
            None,
            lambda: var_engine.generate_variation(
                original_midi_path=source_midi,
                output_dir=output_dir,
                track_type=gen_type,
                key=project.key or "Am",
                bpm=float(bpm),
                variation_strength=variation_strength,
                num_variations=1,
            ),
        )

        if not variation_paths:
            raise RuntimeError("MIDI variation failed")

        variation_midi = variation_paths[0]

        # Step 2: Render with samples
        sd = Path(samples_dir) if samples_dir else DEFAULT_SAMPLES_DIR
        synth = SampleDrumSynthesizer(sd)
        synth.scan_samples()

        assignments = {
            "kick": kick_sample,
            "snare": snare_sample,
            "hihat_c": hihat_c_sample,
            "hihat_o": hihat_o_sample,
            "clap": clap_sample,
            "cowbell": cowbell_sample,
            "crash": crash_sample,
            "perc": perc_sample,
            "rim": rim_sample,
            "snap": snap_sample,
        }

        audio_path = output_dir / f"{gen_type}_sampled_{uuid.uuid4().hex[:8]}.wav"
        await loop.run_in_executor(
            None,
            lambda: synth.render(variation_midi, audio_path, assignments),
        )

        result = GenerationResult(
            request_id=str(uuid.uuid4()),
            audio_path=audio_path,
            midi_path=variation_midi,
            metadata={
                "type": gen_type,
                "strategy": "sample_resynthesis",
                "bpm": bpm,
                "key": project.key,
                "assignments": assignments,
            },
        )

        project.generated_elements.append(result)
        project.update_modified()

        return {
            "status": "completed",
            "type": gen_type,
            "file": audio_path.name,
            "midi_file": variation_midi.name,
            "strategy": "sample_resynthesis",
            "duration": project.reference_track.duration if project.reference_track else 0,
        }
    except Exception as e:
        logger.error(f"Sample generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# Prompt Generation API
# ============================================================

@app.post("/api/project/{project_id}/generate-prompt")
async def generate_prompt(
    project_id: str,
    track_type: str = "drums",
    style: str = "brazilian_funk",
    custom_hint: str = "",
):
    """Generate a detailed AI prompt based on analysis data."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.generators.prompt_generator import PromptGenerator

    generator = PromptGenerator()
    result = generator.generate_prompt(project, track_type, style, custom_hint)

    return {
        "prompt": result.prompt_text,
        "negative_hint": result.negative_hint,
        "track_type": result.track_type,
        "bpm": result.bpm,
        "key": result.key,
        "style": result.style,
        "rationale": result.rationale,
    }


@app.post("/api/project/{project_id}/generate-all-prompts")
async def generate_all_prompts(project_id: str, style: str = "brazilian_funk"):
    """Generate detailed prompts for all track types."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.generators.prompt_generator import PromptGenerator

    generator = PromptGenerator()
    results = generator.generate_all_prompts(project, style)

    return {
        track_type: {
            "prompt": dp.prompt_text,
            "negative_hint": dp.negative_hint,
            "rationale": dp.rationale,
        }
        for track_type, dp in results.items()
    }


# ============================================================
# Mix & Comparison API
# ============================================================

# In-memory mix states
mix_states: dict[str, "MixState"] = {}


@app.post("/api/project/{project_id}/mix/init")
async def init_mix(project_id: str):
    """Initialize mix state with original stems and generated tracks."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.mixer import MixEngine

    # Collect original stems
    original = {}
    for stem in project.stems:
        original[stem.name] = stem.audio_track.file_path

    # Collect generated tracks
    generated = {}
    for elem in project.generated_elements:
        if elem.audio_path and elem.audio_path.exists():
            track_type = elem.metadata.get("type", "unknown")
            generated[track_type] = elem.audio_path

    engine = MixEngine()
    state = engine.create_mix_state(project_id, original, generated)
    mix_states[project_id] = state

    return {"status": "initialized", "state": state.to_dict()}


@app.post("/api/project/{project_id}/mix/set-source")
async def set_mix_source(project_id: str, track_name: str, source: str):
    """Switch a track between 'original' and 'generated'."""
    state = mix_states.get(project_id)
    if not state:
        raise HTTPException(status_code=404, detail="Mix not initialized. Call /mix/init first")

    from beatforge.mixer import MixEngine
    engine = MixEngine()
    engine.set_slot_source(state, track_name, source)

    return {"status": "ok", "state": state.to_dict()}


@app.post("/api/project/{project_id}/mix/set-mute")
async def set_mix_mute(project_id: str, track_name: str, muted: bool):
    """Mute or unmute a track."""
    state = mix_states.get(project_id)
    if not state:
        raise HTTPException(status_code=404, detail="Mix not initialized")

    from beatforge.mixer import MixEngine
    engine = MixEngine()
    engine.set_slot_mute(state, track_name, muted)

    return {"status": "ok", "state": state.to_dict()}


@app.post("/api/project/{project_id}/mix/set-volume")
async def set_mix_volume(project_id: str, track_name: str, volume: float):
    """Set volume for a track."""
    state = mix_states.get(project_id)
    if not state:
        raise HTTPException(status_code=404, detail="Mix not initialized")

    from beatforge.mixer import MixEngine
    engine = MixEngine()
    engine.set_slot_volume(state, track_name, volume)

    return {"status": "ok", "state": state.to_dict()}


@app.post("/api/project/{project_id}/mix/render")
async def render_mix(project_id: str, preset_name: str = ""):
    """Render current mix state to a WAV file."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    state = mix_states.get(project_id)
    if not state:
        # Auto-initialize
        await init_mix(project_id)
        state = mix_states.get(project_id)

    from beatforge.mixer import MixEngine
    engine = MixEngine()

    output_path = project.output_dir / "mixes" / f"mix_{uuid.uuid4().hex[:8]}.wav"

    try:
        result_path = engine.render_mix(state, output_path)
        return {
            "status": "completed",
            "file": str(result_path),
            "filename": result_path.name,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/project/{project_id}/mix/render-preset")
async def render_preset_mix(project_id: str, preset_index: int = 0):
    """Render a specific comparison preset."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.mixer import MixEngine, MixState

    # Collect stems
    original = {}
    for stem in project.stems:
        original[stem.name] = stem.audio_track.file_path

    generated = {}
    for elem in project.generated_elements:
        if elem.audio_path and elem.audio_path.exists():
            track_type = elem.metadata.get("type", "unknown")
            generated[track_type] = elem.audio_path

    engine = MixEngine()
    presets = engine.get_comparison_presets(original, generated)

    if preset_index < 0 or preset_index >= len(presets):
        raise HTTPException(status_code=400, detail=f"Preset index {preset_index} out of range (0-{len(presets)-1})")

    preset = presets[preset_index]
    output_path = project.output_dir / "mixes" / f"{preset.name.replace(' ', '_').lower()}.wav"

    # Create temp state from preset
    state = MixState(project_id=project_id, slots=preset.slots)
    result_path = engine.render_mix(state, output_path)

    return {
        "status": "completed",
        "preset_name": preset.name,
        "description": preset.description,
        "file": str(result_path),
        "filename": result_path.name,
    }


@app.get("/api/project/{project_id}/mix/presets")
async def get_mix_presets(project_id: str):
    """Get all comparison presets."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from beatforge.mixer import MixEngine, MixState

    original = {}
    for stem in project.stems:
        original[stem.name] = stem.audio_track.file_path

    generated = {}
    for elem in project.generated_elements:
        if elem.audio_path and elem.audio_path.exists():
            track_type = elem.metadata.get("type", "unknown")
            generated[track_type] = elem.audio_path

    engine = MixEngine()
    presets = engine.get_comparison_presets(original, generated)

    return {
        "presets": [
            {
                "index": i,
                "name": p.name,
                "description": p.description,
                "tracks": {
                    name: {"source": s.source}
                    for name, s in p.slots.items()
                },
            }
            for i, p in enumerate(presets)
        ]
    }


@app.get("/api/project/{project_id}/mix/audio/{filename}")
async def get_mix_audio(project_id: str, filename: str):
    """Serve a mixed audio file."""
    project = projects.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    file_path = project.output_dir / "mixes" / filename
    if file_path.exists():
        return FileResponse(str(file_path), media_type="audio/wav")

    raise HTTPException(status_code=404, detail="Mix file not found")
