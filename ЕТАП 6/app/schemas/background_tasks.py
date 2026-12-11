from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

TaskStatus = Literal["queued", "running", "completed", "failed"]


class BackgroundTaskResponse(BaseModel):
    id: UUID
    task_type: str
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
    result: dict[str, str | int] | None = None
    error: str | None = None
