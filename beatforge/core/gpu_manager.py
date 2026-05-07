"""GPU/CUDA resource management."""

import logging

logger = logging.getLogger(__name__)


class GPUManager:
    """Manages GPU device allocation for ML models."""

    def __init__(self, preferred_device: str = "auto"):
        self.preferred_device = preferred_device
        self._device = None

    @property
    def device(self) -> str:
        if self._device is None:
            self._device = self._resolve_device()
        return self._device

    def _resolve_device(self) -> str:
        if self.preferred_device == "auto":
            try:
                import torch
                if torch.cuda.is_available():
                    name = torch.cuda.get_device_name(0)
                    mem = torch.cuda.get_device_properties(0).total_mem / (1024**3)
                    logger.info(f"GPU detected: {name} ({mem:.1f} GB)")
                    return "cuda"
            except ImportError:
                pass
            logger.info("No GPU available, using CPU")
            return "cpu"
        return self.preferred_device

    def get_torch_device(self):
        """Return a torch.device object."""
        import torch
        return torch.device(self.device)

    def get_memory_info(self) -> dict:
        """Return GPU memory usage info."""
        if self.device == "cuda":
            try:
                import torch
                return {
                    "allocated_gb": torch.cuda.memory_allocated() / (1024**3),
                    "cached_gb": torch.cuda.memory_reserved() / (1024**3),
                    "total_gb": torch.cuda.get_device_properties(0).total_mem / (1024**3),
                }
            except Exception:
                pass
        return {"device": self.device, "gpu_available": False}

    def clear_cache(self):
        """Clear GPU cache."""
        if self.device == "cuda":
            try:
                import torch
                torch.cuda.empty_cache()
            except Exception:
                pass
