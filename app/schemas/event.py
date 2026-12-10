import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator
from app.models.detection import (
    DetectionStatus,
    LoadSource,
    LoadType,
    VehicleType,
    normalize_vehicle_type,
)

class EventCreate(BaseModel):
    id: Optional[uuid.UUID] = None
    event_uid: str = Field(..., min_length=1, max_length=128)
    event_id: Optional[str] = Field(None, max_length=128)
    camera_id: str = Field(..., min_length=1, max_length=50)
    captured_at: datetime
    plate_raw: str = Field(..., max_length=64)
    plate_text: Optional[str] = Field(None, max_length=64)
    plate_conf: float = Field(default=0.0, ge=0.0, le=1.0)
    plate_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    vehicle_type: VehicleType = VehicleType.UNKNOWN
    vehicle_type_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    vehicle_color: Optional[str] = Field(None, max_length=50)
    vehicle_make: Optional[str] = Field(None, max_length=50)
    vehicle_model: Optional[str] = Field(None, max_length=50)
    speed_kph: Optional[float] = None
    direction: Optional[str] = Field(None, max_length=50)
    direction_rad: Optional[float] = None
    speed_reliability: Optional[float] = None
    color_info: Optional[Any] = None
    model_info: Optional[Any] = None
    speed_info: Optional[Any] = None
    load_type: Optional[LoadType] = LoadType.UNKNOWN
    load_conf: Optional[float] = Field(default=0.0, ge=0.0, le=1.0)
    plate_image_key: Optional[str] = Field(None, max_length=255)
    vehicle_image_key: Optional[str] = Field(None, max_length=255)
    track_id: Optional[str] = Field(None, max_length=64)
    clip_ref: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="allow")

    @model_validator(mode="before")
    @classmethod
    def normalize_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if not payload.get("event_uid") and payload.get("event_id"):
            payload["event_uid"] = payload["event_id"]
        if not payload.get("event_id") and payload.get("event_uid"):
            payload["event_id"] = payload["event_uid"]
        if payload.get("plate_raw") is None and payload.get("plate_text") is not None:
            payload["plate_raw"] = payload["plate_text"]
        if payload.get("plate_conf") is None and payload.get("plate_confidence") is not None:
            payload["plate_conf"] = payload["plate_confidence"]
        if "vehicle_type" in payload:
            payload["vehicle_type"] = normalize_vehicle_type(payload.get("vehicle_type")).value
        return payload

class LateLoadUpdate(BaseModel):
    load_type: LoadType
    load_conf: float = Field(..., ge=0.0, le=1.0)

class DetectionRead(BaseModel):
    id: uuid.UUID
    event_id: str
    event_uid: str
    gate_id: int
    camera_id: str
    captured_at: datetime
    received_at: datetime
    day_serial: int
    plate_raw: str
    plate: str
    plate_text: str
    plate_valid: bool
    plate_conf: float
    plate_confidence: float
    vehicle_type: VehicleType
    vehicle_type_confidence: Optional[float] = None
    vehicle_color: Optional[str] = None
    vehicle_make: Optional[str] = None
    vehicle_model: Optional[str] = None
    speed_kph: Optional[float] = None
    direction: Optional[str] = None
    load_type: LoadType
    load_conf: float
    load_source: LoadSource
    status: DetectionStatus
    media_ready: bool
    plate_image_key: Optional[str] = None
    vehicle_image_key: Optional[str] = None
    thumbnails: Dict[str, str] = Field(default_factory=dict)
    clip_ref: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    @field_validator("vehicle_type", mode="before")
    @classmethod
    def coerce_vehicle_type(cls, val: Any) -> VehicleType:
        return normalize_vehicle_type(val.value if isinstance(val, VehicleType) else val)

    @model_validator(mode="before")
    @classmethod
    def populate_event_aliases(cls, data: Any) -> Any:
        if hasattr(data, "event_uid"):
            return {
                "id": data.id,
                "event_id": data.event_uid,
                "event_uid": data.event_uid,
                "gate_id": data.gate_id,
                "camera_id": data.camera_id,
                "captured_at": data.captured_at,
                "received_at": data.received_at,
                "day_serial": data.day_serial,
                "plate_raw": data.plate_raw,
                "plate": data.plate,
                "plate_text": data.plate or data.plate_raw,
                "plate_valid": data.plate_valid,
                "plate_conf": data.plate_conf,
                "plate_confidence": data.plate_conf,
                "vehicle_type": normalize_vehicle_type(data.vehicle_type.value if hasattr(data.vehicle_type, "value") else data.vehicle_type),
                "vehicle_type_confidence": getattr(data, "vehicle_type_confidence", None),
                "vehicle_color": data.vehicle_color,
                "vehicle_make": data.vehicle_make,
                "vehicle_model": data.vehicle_model,
                "speed_kph": data.speed_kph,
                "direction": data.direction,
                "load_type": data.load_type,
                "load_conf": data.load_conf,
                "load_source": data.load_source,
                "status": data.status,
                "media_ready": data.media_ready,
                "plate_image_key": data.resolved_plate_image_key,
                "vehicle_image_key": data.resolved_vehicle_image_key,
                "thumbnails": data.thumbnails,
                "clip_ref": data.clip_ref,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data

    @field_serializer("captured_at", "received_at", "created_at", "updated_at", when_used="json")
    def serialize_dt(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()

    model_config = ConfigDict(from_attributes=True)
