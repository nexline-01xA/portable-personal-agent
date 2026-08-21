import enum
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum as SAEnum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class DeviceKind(str, enum.Enum):
    LAPTOP = "laptop"
    IPHONE = "iphone"
    ANDROID = "android"
    OTHER = "other"


class DeviceStatus(str, enum.Enum):
    PENDING = "pending"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"


class Device(Base, UUIDMixin, TimestampMixin):
    """A device registered to a user.

    Phase 1 only stores identity (what devices exist, who owns them).
    The actual outbound connection, capability negotiation, and job
    execution described in docs/ARCHITECTURE.md ship in Phase 3 (laptop
    agent) and Phase 6 (iPhone bridge).
    """

    __tablename__ = "devices"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[DeviceKind] = mapped_column(
        SAEnum(
            DeviceKind,
            name="devicekind",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
    )
    status: Mapped[DeviceStatus] = mapped_column(
        SAEnum(
            DeviceStatus,
            name="devicestatus",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        default=DeviceStatus.PENDING,
        nullable=False,
    )
    operating_system: Mapped[str | None] = mapped_column(String(100), nullable=True)
    capabilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
