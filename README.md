# BeatForge - AI-Powered Music Production System

A professional reference-track-based music production system that implements the complete "audio recreation" workflow: from analyzing existing tracks to generating new musical elements with preserved DNA.

## Core Pain Point

Music producers spend hours manually recreating reference tracks note-by-note in their DAW. BeatForge automates this entire workflow by extracting the **musical DNA** (notes, rhythm, groove, chord progressions) from any reference song and regenerating it with completely new instrument sounds -- preserving the feel while creating original content.

## Architecture: Multi-Agent Pipeline

BeatForge uses a **layered multi-agent architecture** where specialized agents handle different stages of the production pipeline, coordinated by a central orchestrator.

```
                    +--------------------------+
                    |    Pipeline Orchestrator   |
                    |   (FastAPI + WebSocket)    |
                    +-----------+--------------+
                                |
          +---------------------+---------------------+
          |                     |                     |
  +-------v-------+   +--------v--------+   +--------v--------+
  |  Layer 1:      |   |  Layer 2:       |   |  Layer 3:       |
  |  Analysis      |   |  Extraction     |   |  Generation     |
  |  Agents        |   |  Agents         |   |  Agents         |
  +-------+--------+   +--------+--------+   +--------+--------+
          |                     |                     |
  +-------v--------+   +--------v--------+   +--------v--------+
  | StemSeparator   |   | MidiExtractor   |   | MidiVariation   |
  | AudioAnalyzer   |   | DrumProcessor   |   | SampleDrumSynth |
  | SpectralAnalyzer|   | MidiQuantizer   |   | MidiSynthesizer |
  | ChordAnalyzer   |   |                 |   | MusicGen        |
  +-----------------+   +-----------------+   +-----------------+
```

### Agent Layers

**Layer 1 -- Analysis Agents** (audio understanding)
- `StemSeparator`: Demucs v4 (Meta) -- 4-track separation (drums/bass/vocals/other)
- `AudioAnalyzer`: BPM detection, key detection, beat grid analysis
- `SpectralAnalyzer`: FFT frequency profiling (sub-bass/bass/mid/high energy)
- `ChordAnalyzer`: Chord progression recognition from chroma features

**Layer 2 -- Extraction Agents** (musical DNA extraction)
- `MidiExtractor`: Spotify basic-pitch -- audio-to-MIDI conversion per stem
- `DrumMidiProcessor`: GM mapping, quantization, velocity normalization, layer separation
- `MidiQuantizer`: Beat-grid quantization with swing support

**Layer 3 -- Generation Agents** (content creation)
- `MidiVariationEngine`: Generates MIDI variations preserving groove (velocity humanization, timing jitter, scale-constrained note substitution)
- `SampleDrumSynthesizer`: Renders MIDI drums using real WAV sample packs
- `MidiSynthesizer`: Renders MIDI to audio (FluidSynth / procedural fallback)
- `MusicGenGenerator`: Meta MusicGen text-to-audio (3-tier fallback: audiocraft → transformers → procedural)

**Cross-Layer Services**
- `StylePromptBuilder`: Auto-generates AI prompts from analysis data
- `PromptGenerator`: Detailed prompt generation with vocal conflict avoidance
- `MixEngine`: Track-level A/B comparison (original vs AI-generated per stem)
- `FLPBuilder`: FL Studio project file generation

### Inter-Agent Communication

Agents communicate through a shared `BeatForgeProject` data model that carries:
- `stems`: Separated audio tracks
- `analysis`: BPM, key, chords, spectral profiles per stem
- `midi_clips`: Extracted MIDI with note events
- `generated_elements`: AI-generated audio + MIDI results

Each agent is a `PipelineStep` that reads from and writes to this shared state, enabling:
- **Parallel execution**: Independent analysis steps run concurrently
- **Partial pipeline**: Start/stop at any stage
- **Caching**: Stem separation results are cached for instant reload

## Core Workflow

```
1. Upload Reference Track
   └─ Any MP3/WAV/FLAC

2. Stem Separation (Demucs v4)
   └─ drums.wav + bass.wav + vocals.wav + other.wav
   └─ Results cached to manifest.json for instant reload

3. Musical Analysis (librosa + essentia)
   └─ BPM, key, beat grid, chord progression, spectral profile

4. MIDI Extraction (basic-pitch)
   └─ Per-stem MIDI with note events
   └─ Fallback: onset detection when basic-pitch unavailable

5. Generation (3 strategies)
   ├─ Sample Drums: Real WAV samples + MIDI variation
   ├─ MIDI Re-Synth: Synthesized sounds + MIDI variation
   └─ MusicGen AI: Text-to-audio generation

6. Mix & Compare
   └─ Per-track original/AI switching with volume/mute
   └─ 8 preset comparison combinations

7. Export
   └─ Organized file output + optional FL Studio .flp
```

## Key Technical Decisions

**MIDI-driven over text-driven generation**: The biggest insight -- text prompts (MusicGen) can describe genres but cannot transfer specific musical content. MIDI extraction captures exact notes and rhythm, making it the correct foundation for style-matching generation.

**3-tier fallback architecture**: MusicGen falls back through audiocraft → transformers → procedural synthesis, ensuring the system always produces output regardless of Python version or GPU availability.

**Sample-based drum synthesis**: Using real WAV drum samples (one-shots) with MIDI patterns produces far more professional results than any procedural or AI-generated drums.

## Quick Start

```bash
# Install core dependencies
pip install -r requirements.txt

# Start the web server
python start_server.py

# Open http://localhost:8000
```

## Project Structure

```
beatforge/
├── core/              # Pipeline engine, GPU manager
├── analyzers/         # Stem separation, audio/spectral/chord analysis
├── extractors/        # MIDI extraction, drum processing, quantization
├── generators/        # AI generation, MIDI synthesis, variation engine
├── assemblers/        # FL Studio export, file organization
├── mixer/             # Mix & compare engine
├── models/            # Data models (AudioTrack, Stem, MIDIClip, etc.)
├── web/               # FastAPI server + frontend UI
│   ├── server.py      # REST API endpoints
│   └── static/        # HTML/CSS/JS frontend
└── utils/             # Audio I/O, MIDI utilities
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Audio Processing | Demucs v4, librosa, soundfile |
| MIDI | basic-pitch, pretty_midi, mido |
| AI Generation | MusicGen (Meta), transformers (HuggingFace) |
| Synthesis | FluidSynth, procedural DSP |
| Backend | FastAPI, uvicorn |
| Frontend | Vanilla JS + CSS (dark theme) |
| Export | pyflp (FL Studio .flp) |

## Target Genres

- Brazilian Funk (Baile Funk / Tamborzao)
- Phonk (Memphis Phonk)
- Hard Bass (Hardstyle)

## License

MIT
