"""Detailed AI prompt generator — builds hyper-specific prompts from analysis data."""

import logging
from dataclasses import dataclass

from beatforge.models.project_state import BeatForgeProject, GenerationRequest
from beatforge.models.analysis_result import AnalysisResult, SpectralProfile

logger = logging.getLogger(__name__)


@dataclass
class DetailedPrompt:
    """A fully constructed prompt with metadata."""
    prompt_text: str
    negative_hint: str  # What to avoid
    track_type: str
    bpm: float
    key: str
    style: str
    rationale: str  # Why this prompt was constructed this way


# ============================================================
# Genre-specific vocabulary banks
# ============================================================

GENRE_VOCAB = {
    "brazilian_funk": {
        "core": ["baile funk", "Brazilian funk", "tamborzao rhythm", "Rio funk"],
        "drums": {
            "instruments": ["tamborzao drum", "surdo bass drum", "pandeiro", "tamborim", "agogo bell"],
            "character": ["syncopated", "percussive", "rhythmic", "polyrhythmic", "groovy"],
            "texture": ["dry punchy kick", "sharp snare crack", "rapid-fire hi-hats", "layered percussion"],
            "pattern": ["four-on-the-floor with syncopation", "tamborzao beat pattern", "heavy syncopated groove"],
        },
        "bass": {
            "instruments": ["808 sub bass", "distorted bass synth", "analog bass", "Moog-style bass"],
            "character": ["heavy", "punchy", "distorted", "saturated", "rumbling", "chest-hitting"],
            "pattern": ["syncopated bass pattern", "root-fifth octave jumps", "sliding 808 notes", "tumbao-inspired"],
            "frequency": ["deep sub-bass 30-60Hz", "mid-bass punch 80-150Hz", "bass distortion harmonics"],
        },
        "melody": {
            "instruments": ["synth lead", "whistle melody", "carioca flute", "bright synth", "brass stab"],
            "character": ["catchy", "memorable", "danceable", "energetic", "hook-driven"],
            "pattern": ["call-and-response", "pentatonic melody", "syncopated riff", "staccato phrases"],
        },
        "chords": {
            "instruments": ["synth pad", "organ stab", "guitar chop", "string ensemble"],
            "character": ["bright", "uplifting", "rhythmic", "staccato"],
            "pattern": ["choppy chord stabs", "rhythmic comping", "arpeggiated patterns"],
        },
    },
    "phonk": {
        "core": ["Memphis phonk", "drift phonk", "dark phonk", "aggressive phonk"],
        "drums": {
            "instruments": ["cowbell", "TR-808 drum machine", "vinyl-crackle layered drums", "hard-hitting kick"],
            "character": ["dark", "aggressive", "punchy", "lo-fi gritty"],
            "texture": ["distorted cowbell pattern", "heavy compressed drums", "vinyl noise texture"],
            "pattern": ["cowbell-driven groove", "trap-influenced pattern", "four-on-the-floor hardstyle"],
        },
        "bass": {
            "instruments": ["distorted 808", "dark sub bass", "saw-wave bass", "FM synthesis bass"],
            "character": ["dark", "menacing", "distorted", "overdriven", "ground-shaking"],
            "pattern": ["sustained bass notes", "sliding 808", "rhythmic bass stabs"],
            "frequency": ["ultra-deep sub 20-40Hz", "distorted harmonics 200-500Hz"],
        },
        "melody": {
            "instruments": ["dark synth pad", "Memphis-style lead", "eerie bell", "detuned synth"],
            "character": ["dark", "eerie", "haunting", "minor-key", "atmospheric"],
            "pattern": ["minor key riff", "descending chromatic line", "repetitive hypnotic motif"],
        },
        "chords": {
            "instruments": ["dark pad", "string ensemble", "choir pad", "detuned synth chord"],
            "character": ["dark", "suspenseful", "atmospheric", "minor-key"],
            "pattern": ["sustained minor chords", "dark atmospheric pads"],
        },
    },
    "hard_bass": {
        "core": ["hardstyle", "hard bass", "reverse bass", "euphoric hardstyle"],
        "drums": {
            "instruments": ["hardstyle kick", "punchy distorted kick", "clap", "crash cymbal"],
            "character": ["powerful", "punchy", "distorted", "driving"],
            "texture": ["four-on-the-floor kick pattern", "hardstyle distorted kick"],
            "pattern": ["driving four-on-the-floor", "offbeat bass pattern"],
        },
        "bass": {
            "instruments": ["reverse bass", "hardstyle kick-bass", "distorted sine bass"],
            "character": ["aggressive", "distorted", "punchy", "reverse-attack"],
            "pattern": ["reverse bass pattern", "offbeat bass", "kick-bass combo"],
            "frequency": ["mid-bass punch 80-200Hz", "distorted harmonics"],
        },
        "melody": {
            "instruments": ["supersaw lead", "euphoric synth", "trance lead", "distorted lead"],
            "character": ["euphoric", "energetic", "uplifting", "driving"],
            "pattern": ["euphoric melody", "trance-inspired lead line"],
        },
        "chords": {
            "instruments": ["supersaw pad", "trance pad", "string ensemble"],
            "character": ["euphoric", "massive", "wide stereo"],
            "pattern": ["big room chords", "trance progression"],
        },
    },
}

# ============================================================
# Vocal conflict avoidance rules
# ============================================================

VOCAL_CONFLICT_RULES = {
    "melody": [
        "Avoid frequency range 300Hz-3kHz where vocals are dominant",
        "Use higher register above 4kHz or lower register below 200Hz",
        "Keep melody sparse during vocal sections, denser during instrumental breaks",
        "Use staccato or plucked sounds rather than sustained notes that mask vocals",
        "Leave space in the arrangement — do not fill every moment with melody",
        "Prefer short melodic phrases with gaps, avoid continuous melodic lines",
    ],
    "chords": [
        "Use mid-sparse voicings, avoid dense chords in the 500Hz-2kHz vocal range",
        "Prefer staccato chord stabs over sustained pads during vocal sections",
        "Use sidechain-style ducking rhythm — reduce volume on vocal beats",
        "Keep chord voicings in higher register (above C4) or very low (below C2)",
        "Use rhythmic chops rather than continuous chord sustains",
    ],
    "bass": [
        "Keep bass below 200Hz, avoid upper harmonics that clash with vocals",
        "Use clean sub-bass for vocal sections, distortion for instrumental breaks",
        "Avoid mid-range bass tones (200-500Hz) that compete with vocal body",
    ],
    "drums": [
        "Drums can coexist with vocals — focus on rhythmic complementarity",
        "Avoid excessive cymbal/shaker frequencies (6-10kHz) that add harshness over vocals",
        "Keep kick drum tight and short to avoid muddying vocal clarity",
    ],
}

# ============================================================
# Prompt builder
# ============================================================

class PromptGenerator:
    """Generate hyper-detailed prompts for AI music generation."""

    def generate_prompt(
        self,
        project: BeatForgeProject,
        track_type: str,
        style: str = "brazilian_funk",
        custom_hint: str = "",
    ) -> DetailedPrompt:
        """Build a detailed prompt from project analysis data."""

        bpm = project.bpm or 130
        key = project.key or "Am"
        vocab = GENRE_VOCAB.get(style, GENRE_VOCAB["brazilian_funk"])
        track_vocab = vocab.get(track_type, vocab.get("melody", {}))

        # Get analysis data
        analysis = self._get_primary_analysis(project)
        profile = analysis.spectral_profile if analysis else None

        # Build prompt parts
        parts = []

        # 1. Opening: genre + role
        genre_str = ", ".join(vocab.get("core", ["electronic"]))
        parts.append(f"A {track_type} track in the style of {genre_str}")

        # 2. Tempo and key
        parts.append(f"Tempo: exactly {int(bpm)} BPM, key of {key}")

        # 3. Track-specific details
        if isinstance(track_vocab, dict):
            instruments = track_vocab.get("instruments", [])
            character = track_vocab.get("character", [])
            texture = track_vocab.get("texture", [])
            pattern = track_vocab.get("pattern", [])
            frequency = track_vocab.get("frequency", [])

            if instruments:
                parts.append(f"Instruments: {', '.join(instruments[:3])}")
            if character:
                parts.append(f"Character: {', '.join(character[:4])}")
            if texture:
                parts.append(f"Texture: {', '.join(texture[:2])}")
            if pattern:
                parts.append(f"Rhythm pattern: {', '.join(pattern[:2])}")
            if frequency:
                parts.append(f"Frequency focus: {', '.join(frequency[:2])}")

        # 4. Energy profile matching
        if profile:
            energy_desc = self._describe_energy(profile)
            if energy_desc:
                parts.append(f"Energy profile: {energy_desc}")

        # 5. Chord progression hint
        if analysis and analysis.chords:
            chord_str = self._extract_chord_progression(analysis)
            if chord_str:
                parts.append(f"Chord progression reference: {chord_str}")

        # 6. Vocal conflict avoidance (critical)
        vocal_rules = VOCAL_CONFLICT_RULES.get(track_type, [])
        if vocal_rules and project.get_stem("vocals"):
            parts.append("VOCAL COMPATIBILITY REQUIREMENTS:")
            for rule in vocal_rules[:3]:
                parts.append(f"  - {rule}")

        # 7. Quality constraints
        parts.append("Production quality: professional, clean mix-ready, suitable for DAW import")

        # 8. Custom hint
        if custom_hint:
            parts.append(f"Additional direction: {custom_hint}")

        prompt_text = ". ".join(parts) + "."

        # Build negative hint
        negative = self._build_negative_hint(track_type, style, project)

        # Build rationale
        rationale = self._build_rationale(project, track_type, style)

        return DetailedPrompt(
            prompt_text=prompt_text,
            negative_hint=negative,
            track_type=track_type,
            bpm=bpm,
            key=key,
            style=style,
            rationale=rationale,
        )

    def generate_all_prompts(
        self,
        project: BeatForgeProject,
        style: str = "brazilian_funk",
    ) -> dict[str, DetailedPrompt]:
        """Generate prompts for all track types."""
        results = {}
        for track_type in ["drums", "bass", "melody", "chords"]:
            results[track_type] = self.generate_prompt(project, track_type, style)
        return results

    def _get_primary_analysis(self, project: BeatForgeProject) -> AnalysisResult | None:
        """Get the most relevant analysis result."""
        for tid, result in project.analysis.items():
            return result
        return None

    def _describe_energy(self, profile: SpectralProfile) -> str:
        """Describe energy distribution as text for the prompt."""
        parts = []

        if profile.sub_bass_energy > 0.2:
            parts.append("heavy sub-bass presence")
        elif profile.sub_bass_energy > 0.1:
            parts.append("moderate sub-bass")

        if profile.bass_energy > 0.3:
            parts.append("dominant bass frequencies")
        elif profile.bass_energy > 0.2:
            parts.append("strong bass foundation")

        if profile.mid_energy > 0.4:
            parts.append("mid-focused, warm tone")
        elif profile.mid_energy > 0.3:
            parts.append("balanced midrange")

        if profile.high_energy > 0.25:
            parts.append("bright, airy high end")
        elif profile.high_energy > 0.15:
            parts.append("controlled highs")

        return ", ".join(parts) if parts else "balanced energy distribution"

    def _extract_chord_progression(self, analysis: AnalysisResult) -> str:
        """Extract a simplified chord progression string."""
        if not analysis.chords:
            return ""

        # Get unique chords in order
        seen = []
        for c in analysis.chords:
            if c.chord not in seen:
                seen.append(c.chord)
            if len(seen) >= 8:
                break

        return " → ".join(seen) if seen else ""

    def _build_negative_hint(self, track_type: str, style: str, project: BeatForgeProject) -> str:
        """Build a 'what to avoid' description."""
        negatives = []

        # Vocal conflict
        if project.get_stem("vocals") and track_type in ("melody", "chords"):
            negatives.append("Do NOT generate any vocal sounds, singing, or speech")
            negatives.append("Do NOT occupy the 300Hz-3kHz vocal frequency range with sustained tones")
            negatives.append("Do NOT create continuous melodic lines that would clash with existing vocals")

        # Style-specific negatives
        if style == "brazilian_funk":
            if track_type == "drums":
                negatives.append("Do NOT use jazz brush sounds or soft brushwork")
            if track_type == "bass":
                negatives.append("Do NOT use acoustic upright bass or clean fingerstyle")
        elif style == "phonk":
            negatives.append("Do NOT use happy major-key melodies")
            negatives.append("Do NOT use bright cheerful sounds")
        elif style == "hard_bass":
            negatives.append("Do NOT use slow tempos or half-time feels")

        # General negatives
        negatives.append("No background noise, vinyl crackle, or hiss unless intentional")
        negatives.append("No clipping or digital distortion artifacts")

        return ". ".join(negatives) + "." if negatives else ""

    def _build_rationale(self, project: BeatForgeProject, track_type: str, style: str) -> str:
        """Explain why this prompt was built this way."""
        parts = []
        parts.append(f"Generated for {track_type} in {style} style")
        parts.append(f"Based on reference track analysis: {project.bpm:.0f} BPM, {project.key}")

        if project.get_stem("vocals"):
            parts.append("Vocal stem detected — prompt includes frequency conflict avoidance rules")

        analysis = self._get_primary_analysis(project)
        if analysis and analysis.chords:
            chord_count = len(set(c.chord for c in analysis.chords))
            parts.append(f"Chord progression with {chord_count} unique chords incorporated")

        return ". ".join(parts)
