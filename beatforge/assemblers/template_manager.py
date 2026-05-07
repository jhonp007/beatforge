"""FL Studio template management."""

import logging
from pathlib import Path
import shutil

logger = logging.getLogger(__name__)


class TemplateManager:
    """Manage FLP templates for different genres."""

    DEFAULT_TEMPLATES = {
        "default": "default.flp",
        "funk": "funk_template.flp",
        "phonk": "phonk_template.flp",
        "hard_bass": "hard_bass_template.flp",
    }

    def __init__(self, templates_dir: Path | None = None):
        self.templates_dir = templates_dir or Path(__file__).parent.parent.parent / "resources" / "templates"

    def get_template(self, name: str) -> Path | None:
        """Get template path by name."""
        template_file = self.DEFAULT_TEMPLATES.get(name, f"{name}.flp")
        path = self.templates_dir / template_file
        if path.exists():
            return path
        logger.warning(f"Template not found: {path}")
        return None

    def list_templates(self) -> list[str]:
        """List available templates."""
        templates = []
        if self.templates_dir.exists():
            for f in self.templates_dir.glob("*.flp"):
                templates.append(f.stem)
        return templates

    def install_template(self, source_path: Path, name: str):
        """Install a new template."""
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        dst = self.templates_dir / f"{name}.flp"
        shutil.copy2(str(source_path), str(dst))
        logger.info(f"Installed template: {dst}")
