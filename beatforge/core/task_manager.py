"""Task scheduling manager using QThreadPool."""

import logging
from enum import Enum
from typing import Any, Callable
import uuid

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskInfo:
    def __init__(self, task_id: str, name: str):
        self.id = task_id
        self.name = name
        self.status = TaskStatus.PENDING
        self.progress: float = 0.0
        self.result: Any = None
        self.error: str | None = None


class TaskManager:
    """Manages background task execution."""

    def __init__(self):
        self._tasks: dict[str, TaskInfo] = {}
        self._workers: dict[str, Any] = {}

    def submit(self, name: str, func: Callable, *args, **kwargs) -> str:
        """Submit a task for background execution. Returns task_id."""
        task_id = str(uuid.uuid4())
        task = TaskInfo(task_id, name)
        self._tasks[task_id] = task

        try:
            from PyQt6.QtCore import QRunnable, QThreadPool, pyqtSignal, QObject

            class Signals(QObject):
                finished = pyqtSignal(str, object)
                error = pyqtSignal(str, str)
                progress = pyqtSignal(str, float)

            class Worker(QRunnable):
                def __init__(self, task_id, func, args, kwargs):
                    super().__init__()
                    self.task_id = task_id
                    self.func = func
                    self.args = args
                    self.kwargs = kwargs
                    self.signals = Signals()

                def run(self):
                    try:
                        result = self.func(*self.args, **self.kwargs)
                        self.signals.finished.emit(self.task_id, result)
                    except Exception as e:
                        self.signals.error.emit(self.task_id, str(e))

            worker = Worker(task_id, func, args, kwargs)
            self._workers[task_id] = worker

            pool = QThreadPool.globalInstance()
            task.status = TaskStatus.RUNNING
            pool.start(worker)

        except ImportError:
            # No PyQt6 available, run synchronously
            logger.info("No PyQt6, running task synchronously")
            task.status = TaskStatus.RUNNING
            try:
                result = func(*args, **kwargs)
                task.status = TaskStatus.COMPLETED
                task.result = result
            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                raise

        return task_id

    def get_task(self, task_id: str) -> TaskInfo | None:
        return self._tasks.get(task_id)

    def cancel(self, task_id: str):
        task = self._tasks.get(task_id)
        if task and task.status == TaskStatus.RUNNING:
            task.status = TaskStatus.CANCELLED

    def get_all_tasks(self) -> list[TaskInfo]:
        return list(self._tasks.values())
