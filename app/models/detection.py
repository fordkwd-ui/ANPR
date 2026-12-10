import enum
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    TypeDecorator,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class CaseInsensitiveEnum(TypeDecorator):
    impl = String
    cache_ok = True

    def __init__(self, enum_cls, length: int = 32, default=None):
        self.enum_cls = enum_cls
        self.default_member = default
        super().__init__(length=length)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, self.enum_cls):
            return value.name
        raw = str(value).strip()
        if not raw:
            return self.default_member.name if self.default_member else None
        try:
            return self.enum_cls(raw.lower()).name
        except ValueError:
            pass
        try:
            return self.enum_cls[raw.upper()].name
        except KeyError:
            return self.default_member.name if self.default_member else raw.upper()

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, self.enum_cls):
            return value
        raw = str(value).strip()
        try:
            return self.enum_cls(raw.lower())
        except ValueError:
            pass
        try:
            return self.enum_cls[raw.upper()]
        except KeyError:
            return self.default_member if self.default_member is not None else raw

class VehicleType(str, enum.Enum):
    CAR = "car"
    MOTORCYCLE = "motorcycle"
    AUTO_RICKSHAW = "auto_rickshaw"
    VAN = "van"
    BUS = "bus"
    TRUCK = "truck"
    UNKNOWN = "unknown"
    PICKUP = "pickup"
    SUV = "suv"
    TRICYCLE = "tricycle"
    OTHER = "other"

CANONICAL_VEHICLE_TYPES = {
    "car",
    "motorcycle",
    "auto_rickshaw",
    "van",
    "bus",
    "truck",
    "unknown",
}

def normalize_vehicle_type(value: Any) -> VehicleType:
    if not value:
        return VehicleType.UNKNOWN
    raw = value.value if isinstance(value, enum.Enum) else str(value)
    v = raw.strip().lower()
    mapping = {
        "car": VehicleType.CAR,
        "automobile": VehicleType.CAR,
        "sedan": VehicleType.CAR,
        "hatchback": VehicleType.CAR,
        "suv": VehicleType.SUV,
        "pickup": VehicleType.PICKUP,
        "van": VehicleType.VAN,
        "minivan": VehicleType.VAN,
        "bus": VehicleType.BUS,
        "truck": VehicleType.TRUCK,
        "lorry": VehicleType.TRUCK,
        "motorcycle": VehicleType.MOTORCYCLE,
        "motorbike": VehicleType.MOTORCYCLE,
        "bike": VehicleType.MOTORCYCLE,
        "scooter": VehicleType.MOTORCYCLE,
        "two_wheeler": VehicleType.MOTORCYCLE,
        "auto_rickshaw": VehicleType.AUTO_RICKSHAW,
        "autorickshaw": VehicleType.AUTO_RICKSHAW,
        "auto": VehicleType.AUTO_RICKSHAW,
        "rickshaw": VehicleType.AUTO_RICKSHAW,
        "tricycle": VehicleType.AUTO_RICKSHAW,
        "other": VehicleType.UNKNOWN,
        "unknown": VehicleType.UNKNOWN,
        "vehicle": VehicleType.UNKNOWN,
        "bicycle": VehicleType.UNKNOWN,
    }
    if v in mapping:
        return mapping[v]
    try:
        return VehicleType(v)
    except ValueError:
        return VehicleType.UNKNOWN

class LoadType(str, enum.Enum):
    TIMBER_LOGS = "timber_logs"
    BAMBOO = "bamboo"
    SAND = "sand"
    STONE_GRAVEL = "stone_gravel"
    BAGS = "bags"
    EMPTY = "empty"
    COVERED = "covered"
    OTHER = "other"
    UNKNOWN = "unknown"

class LoadSource(str, enum.Enum):
    AUTO = "auto"
    MANUAL = "manual"

class DetectionStatus(str, enum.Enum):
    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    CORRECTED = "corrected"

class MediaKind(str, enum.Enum):
    PLATE = "plate"
    SCENE = "scene"
    LOAD_THUMB = "load_thumb"
    LOAD_FULL = "load_full"

class Detection(Base):
    __tablename__ = "detections"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    event_uid: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    gate_id: Mapped[int] = mapped_column(Integer, ForeignKey("gates.id", ondelete="CASCADE"), nullable=False)
    camera_id: Mapped[str] = mapped_column(String(50), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    day_serial: Mapped[int] = mapped_column(Integer, nullable=False)

    plate_raw: Mapped[str] = mapped_column(String(64), nullable=False)
    plate: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    plate_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    plate_conf: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    vehicle_type: Mapped[VehicleType] = mapped_column(
        CaseInsensitiveEnum(VehicleType, length=32, default=VehicleType.UNKNOWN),
        default=VehicleType.UNKNOWN,
        nullable=False,
    )
    vehicle_type_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vehicle_color: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    plate_image_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    vehicle_image_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    load_type: Mapped[LoadType] = mapped_column(
        CaseInsensitiveEnum(LoadType, length=32, default=LoadType.UNKNOWN),
        default=LoadType.UNKNOWN,
        nullable=False,
    )
    load_conf: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    load_source: Mapped[LoadSource] = mapped_column(
        CaseInsensitiveEnum(LoadSource, length=20, default=LoadSource.AUTO),
        default=LoadSource.AUTO,
        nullable=False,
    )

    status: Mapped[DetectionStatus] = mapped_column(
        CaseInsensitiveEnum(DetectionStatus, length=20, default=DetectionStatus.NEEDS_REVIEW),
        default=DetectionStatus.NEEDS_REVIEW,
        nullable=False,
    )
    media_ready: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    clip_ref: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    raw_event: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    media: Mapped[List["Media"]] = relationship("Media", back_populates="detection", cascade="all, delete-orphan")
    corrections: Mapped[List["Correction"]] = relationship(
        "Correction", back_populates="detection", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_detections_veh_load", "vehicle_type", "load_type"),
    )

    @property
    def event_id(self) -> str:
        return self.event_uid

    @property
    def plate_text(self) -> str:
        return self.plate or self.plate_raw

    @property
    def plate_confidence(self) -> float:
        return self.plate_conf

    @property
    def resolved_plate_image_key(self) -> Optional[str]:
        if self.plate_image_key:
            return self.plate_image_key
        try:
            from sqlalchemy.orm import attributes
            loaded_media = attributes.instance_state(self).dict.get("media")
            if loaded_media:
                for m in loaded_media:
                    if m.kind == MediaKind.PLATE and m.object_key:
                        return m.object_key
        except Exception:
            pass
        return None

    @property
    def resolved_vehicle_image_key(self) -> Optional[str]:
        if self.vehicle_image_key:
            return self.vehicle_image_key
        try:
            from sqlalchemy.orm import attributes
            loaded_media = attributes.instance_state(self).dict.get("media")
            if loaded_media:
                for m in loaded_media:
                    if m.kind == MediaKind.SCENE and m.object_key:
                        return m.object_key
        except Exception:
            pass
        return None

    @property
    def vehicle_make(self) -> Optional[str]:
        if self.raw_event and isinstance(self.raw_event, dict):
            return self.raw_event.get("vehicle_make")
        return None

    @property
    def vehicle_model(self) -> Optional[str]:
        if self.raw_event and isinstance(self.raw_event, dict):
            return self.raw_event.get("vehicle_model")
        return None

    @property
    def speed_kph(self) -> Optional[float]:
        if self.raw_event and isinstance(self.raw_event, dict):
            val = self.raw_event.get("speed_kph")
            if val is not None:
                try:
                    return float(val)
                except (ValueError, TypeError):
                    pass
        return None

    @property
    def direction(self) -> Optional[str]:
        if self.raw_event and isinstance(self.raw_event, dict):
            return self.raw_event.get("direction")
        return None

    @property
    def thumbnails(self) -> Dict[str, str]:
        from app.core.security import sign_media_key
        from app.config import get_settings
        expire = get_settings().PRESIGNED_URL_EXPIRE_SECONDS
        res: Dict[str, str] = {}
        try:
            from sqlalchemy.orm import attributes
            loaded_media = attributes.instance_state(self).dict.get("media")
            if loaded_media:
                for m in loaded_media:
                    if getattr(m, "object_key", None):
                        k = m.kind.value if hasattr(m.kind, "value") else str(m.kind)
                        clean_key = m.object_key.lstrip("/")
                        exp, sig = sign_media_key(clean_key, expire_seconds=expire)
                        url = f"/api/v1/media/{clean_key}?exp={exp}&sig={sig}"
                        res[k] = url
                        if k == MediaKind.SCENE.value:
                            res["vehicle"] = url
        except Exception:
            pass

        if self.plate_image_key and "plate" not in res:
            clean_key = self.plate_image_key.lstrip("/")
            exp, sig = sign_media_key(clean_key, expire_seconds=expire)
            res["plate"] = f"/api/v1/media/{clean_key}?exp={exp}&sig={sig}"

        if self.vehicle_image_key and "vehicle" not in res:
            clean_key = self.vehicle_image_key.lstrip("/")
            exp, sig = sign_media_key(clean_key, expire_seconds=expire)
            url = f"/api/v1/media/{clean_key}?exp={exp}&sig={sig}"
            res["vehicle"] = url
            res.setdefault("scene", url)

        return res

class Media(Base):
    __tablename__ = "media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    detection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("detections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[MediaKind] = mapped_column(
        CaseInsensitiveEnum(MediaKind, length=20),
        nullable=False,
    )
    object_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    detection: Mapped["Detection"] = relationship("Detection", back_populates="media")

class Correction(Base):
    __tablename__ = "corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    detection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("detections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field: Mapped[str] = mapped_column(String(50), nullable=False)
    old_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    detection: Mapped["Detection"] = relationship("Detection", back_populates="corrections")
