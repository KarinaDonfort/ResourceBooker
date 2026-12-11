import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from app.schemas.background_tasks import BackgroundTaskResponse

logger = logging.getLogger(__name__)
TaskState = Literal["queued", "running", "completed", "failed"]


@dataclass
class ReminderJob:
    task_id: UUID
    booking_id: int
    starts_at: str
    resource_name: str


class NotificationTaskManager:
    def __init__(self, processing_delay_seconds: float = 0.1) -> None:
        self.processing_delay_seconds = processing_delay_seconds
        self._queue: asyncio.Queue[ReminderJob | None] = asyncio.Queue()
        self._tasks: dict[UUID, BackgroundTaskResponse] = {}
        self._worker: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._worker is not None:
            raise RuntimeError("Notification task manager is already running")
        self._worker = asyncio.create_task(
            self._run_worker(),
            name="booking-reminder-worker",
        )

    async def stop(self) -> None:
        if self._worker is None:
            return
        await self._queue.join()
        await self._queue.put(None)
        await self._worker
        self._worker = None

    async def enqueue_reminder(
        self,
        *,
        booking_id: int,
        starts_at: str,
        resource_name: str,
    ) -> BackgroundTaskResponse:
        if self._worker is None:
            raise RuntimeError("Notification task manager is not running")
        now = datetime.now(UTC)
        task = BackgroundTaskResponse(
            id=uuid4(),
            task_type="booking_reminder",
            status="queued",
            created_at=now,
            updated_at=now,
        )
        self._tasks[task.id] = task
        await self._queue.put(
            ReminderJob(
                task_id=task.id,
                booking_id=booking_id,
                starts_at=starts_at,
                resource_name=resource_name,
            )
        )
        return task

    def get_task(self, task_id: UUID) -> BackgroundTaskResponse | None:
        return self._tasks.get(task_id)

    async def _run_worker(self) -> None:
        while True:
            job = await self._queue.get()
            try:
                if job is None:
                    return
                self._set_status(job.task_id, "running")
                await asyncio.sleep(self.processing_delay_seconds)
                task = self._tasks[job.task_id]
                self._tasks[job.task_id] = task.model_copy(
                    update={
                        "status": "completed",
                        "updated_at": datetime.now(UTC),
                        "result": {
                            "booking_id": job.booking_id,
                            "resource_name": job.resource_name,
                            "starts_at": job.starts_at,
                            "message": (
                                f"Reminder prepared for {job.resource_name} "
                                f"at {job.starts_at}"
                            ),
                        },
                    }
                )
            except Exception:
                logger.exception("Background reminder task failed")
                if job is not None:
                    self._set_status(
                        job.task_id,
                        "failed",
                        error="Reminder could not be processed",
                    )
            finally:
                self._queue.task_done()

    def _set_status(
        self,
        task_id: UUID,
        status: TaskState,
        *,
        error: str | None = None,
    ) -> None:
        task = self._tasks[task_id]
        self._tasks[task_id] = task.model_copy(
            update={
                "status": status,
                "updated_at": datetime.now(UTC),
                "error": error,
            }
        )
