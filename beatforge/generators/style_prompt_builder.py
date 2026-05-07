"""Auto-build AI prompts from analysis data."""

import logging
from beatforge.models.project_state import GenerationRequest
from beatforge.models.analysis_result import SpectralProfile

logger = logging.getLogger(__name__)


class StylePromptBuilder:
    """Build text prompts for MusicGen based on analysis results."""

    GENRE_KEYWORDS = {
        "brazilian_funk": {
            "core": ["baile funk", "Brazilian bass", "tamborzão rhythm"],
            "drums": ["heavy percussion", "sharp snare", "fast hi-hats", "tamborzão beat"],
            "bass": ["distorted 808 bass", "heavy sub bass", "punchy bass", "Brazilian bass"],
            "melody": ["catchy synth melody", "whistle melody", "funk synth lead"],
            "chords": ["synth chords", "funk stabs", "bright pads"],
        },
        "phonk": {
            "core": ["Memphis phonk", "dark phonk", "cowbell rhythm"],
            "drums": ["cowbell pattern", "dark trap drums", "punchy kick", "sharp hi-hats"],
            "bass": ["distorted 808", "dark sub bass", "heavy bass"],
            "melody": ["dark synth melody", "Memphis synth", "eerie melody"],
            "chords": ["dark chords", "minor key pads", "moody synth"],
        },
        "hard_bass": {
            "core": ["hardstyle", "hard bass", "reverse bass"],
            "drums": ["hardstyle kick", "punchy drums", "four on the floor"],
            "bass": ["reverse bass", "distorted kick bass", "hard bass"],
            "melody": ["hard synth lead", "euphoric melody", "distorted lead"],
            "chords": ["hard synth chords", "euphoric pads"],
        },
    }

    def build(self, request: GenerationRequest) -> str:
        """Build a prompt from the generation request."""
        genre = self._detect_genre(request)
        genre_data = self.GENRE_KEYWORDS.get(genre, self.GENRE_KEYWORDS["brazilian_funk"])

        parts = []

        # Add genre core keywords
        parts.extend(genre_data.get("core", []))

        # Add type-specific keywords
        type_keywords = genre_data.get(request.type, [])
        parts.extend(type_keywords)

        # Add BPM
        if request.bpm > 0:
            parts.append(f"{int(request.bpm)} BPM")

        # Add key
        if request.key:
            parts.append(f"{request.key} key")

        # Add style tags
        parts.extend(request.style_tags)

        # Add energy level based on spectral profile
        if request.reference_profile:
            energy_desc = self._describe_energy(request.reference_profile)
            if energy_desc:
                parts.append(energy_desc)

        prompt = ", ".join(parts)
        logger.info(f"Built prompt: {prompt}")
        return prompt

    def _detect_genre(self, request: GenerationRequest) -> str:
        """Detect genre from style tags and BPM."""
        for tag in request.style_tags:
            tag_lower = tag.lower().replace(" ", "_")
            if tag_lower in self.GENRE_KEYWORDS:
                return tag_lower

        # Guess from BPM
        if request.bpm >= 140:
            return "hard_bass"
        elif request.bpm >= 125:
            return "phonk"
        else:
            return "brazilian_funk"

    def _describe_energy(self, profile: SpectralProfile) -> str:
        """Describe the energy profile as text."""
        if profile.bass_energy > 0.4:
            return "bass heavy, powerful low end"
        elif profile.high_energy > 0.3:
            return "bright, crisp high end"
        elif profile.mid_energy > 0.5:
            return "mid-focused, warm"
        return ""
