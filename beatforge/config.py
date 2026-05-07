"""Global configuration for BeatForge."""

from dataclasses import dataclass, field
from pathlib import Path
import json
import os


@dataclass
class BeatForgeConfig:
    # Paths
    project_root: Path = field(default_factory=lambda: Path.cwd())
    output_dir: Path = field(default_factory=lambda: Path.cwd() / "output")
    models_cache_dir: Path = field(default_factory=lambda: Path.home() / ".beatforge" / "models")

    # Audio settings
    sample_rate: int = 44100
    audio_format: str = "wav"
    audio_bit_depth: int = 16

    # Demucs settings
    demucs_model: str = "htdemucs_ft"  # htdemucs_ft (4-track high quality) or htdemucs_6s (6-track)
    demucs_device: str = "auto"  # "auto", "cuda", "cpu"
    demucs_shifts: int = 1  # Number of random shifts for better quality
    demucs_overlap: float = 0.25

    # Analysis settings
    bpm_range: tuple[int, int] = (60, 200)

    # MIDI extraction settings
    midi_confidence_threshold: float = 0.5
    midi_quantize_resolution: int = 16  # 16th notes

    # AI generation settings
    musicgen_model_size: str = "large"  # "small", "medium", "large"
    musicgen_default_duration: float = 8.0  # seconds
    musicgen_temperature: float = 1.0
    musicgen_top_k: int = 250

    # FL Studio settings
    flp_template: str = "default"

    # GUI settings
    theme: str = "dark"
    window_width: int = 1400
    window_height: int = 900

    # Genre presets
    genre_keywords: dict = field(default_factory=lambda: {
        "brazilian_funk": {
            "keywords": ["baile funk", "Brazilian bass", "heavy percussion", "tamborzão"],
            "bpm_range": (120, 145),
            "typical_keys": ["Am", "Dm", "Em", "Gm"],
        },
        "phonk": {
            "keywords": ["Memphis phonk", "cowbell", "dark synth", "distorted 808"],
            "bpm_range": (125, 155),
            "typical_keys": ["Am", "Dm", "Cm", "Fm"],
        },
        "hard_bass": {
            "keywords": ["hardstyle bass", "reverse bass", "kick distortion", "hard bass"],
            "bpm_range": (130, 160),
            "typical_keys": ["Am", "Em", "Dm"],
        },
    })

    def ensure_dirs(self):
        """Create required directories."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.models_cache_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def load(cls, path: Path | None = None) -> "BeatForgeConfig":
        """Load config from JSON file, falling back to defaults."""
        config = cls()
        if path and path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for key, value in data.items():
                if hasattr(config, key):
                    setattr(config, key, value)
        return config

    def save(self, path: Path):
        """Save config to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {}
        for k, v in self.__dict__.items():
            if isinstance(v, Path):
                data[k] = str(v)
            else:
                data[k] = v
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# Global config singleton
_config: BeatForgeConfig | None = None


def get_config() -> BeatForgeConfig:
    global _config
    if _config is None:
        env_path = os.environ.get("BEATFORGE_CONFIG", "").strip()
        config_path = Path(env_path) if env_path else None
        _config = BeatForgeConfig.load(config_path if config_path and config_path.is_file() else None)
        _config.ensure_dirs()
    return _config


def set_config(config: BeatForgeConfig):
    global _config
    _config = config
