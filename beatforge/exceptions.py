"""Custom exception hierarchy for BeatForge."""


class BeatForgeError(Exception):
    """Base exception for all BeatForge errors."""


class SeparationError(BeatForgeError):
    """Raised when stem separation fails."""


class AnalysisError(BeatForgeError):
    """Raised when audio analysis fails."""


class ExtractionError(BeatForgeError):
    """Raised when MIDI extraction fails."""


class GenerationError(BeatForgeError):
    """Raised when AI generation fails."""


class AssemblyError(BeatForgeError):
    """Raised when FL Studio project assembly fails."""


class GPUError(BeatForgeError):
    """Raised when GPU operations fail."""


class ConfigError(BeatForgeError):
    """Raised for configuration issues."""
