import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.device import DeviceKind, DeviceStatus


class DeviceCreate(BaseModel):
    name: str
    kind: DeviceKind
    operating_system: str | None = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: DeviceKind
    status: DeviceStatus
    operating_system: str | None
    capabilities: list[str]
    last_seen_at: datetime | None
    created_at: datetime
