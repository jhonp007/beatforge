"""File system utilities."""

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)


class FileUtils:
    """File system helpers."""

    SUPPORTED_AUDIO = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"}

    @staticmethod
    def is_audio_file(path: Path) -> bool:
        return path.suffix.lower() in FileUtils.SUPPORTED_AUDIO

    @staticmethod
    def ensure_dir(path: Path) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def safe_filename(name: str) -> str:
        """Sanitize filename."""
        return "".join(c if c.isalnum() or c in "._-" else "_" for c in name)

    @staticmethod
    def get_audio_files(directory: Path) -> list[Path]:
        """Get all audio files in a directory."""
        files = []
        for f in sorted(directory.iterdir()):
            if f.is_file() and FileUtils.is_audio_file(f):
                files.append(f)
        return files
