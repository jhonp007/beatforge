"""Base worker thread."""

from PyQt6.QtCore import QThread, pyqtSignal


class BaseWorker(QThread):
    """Base class for background worker threads."""

    progress = pyqtSignal(str, float)   # (step_name, progress_0_to_1)
    finished = pyqtSignal(object)        # result
    error = pyqtSignal(str)              # error message
    log = pyqtSignal(str)                # log message

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled
