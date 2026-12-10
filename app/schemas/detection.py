import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.models.detection import (
    DetectionStatus,
    LoadSource,
    LoadType,
    VehicleType,
    normalize_vehicle_type,
)

class CorrectionRead(BaseModel):
    id: int
    field: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    user_id: Optional[int] = None
    at: datetime

    model_config = ConfigDict(from_attributes=True)

class DetectionListItem(BaseModel):
    id: uuid.UUID
    event_id: str
    event_uid: str
    day_serial: int
    gate_id: int
    camera_id: str
    captured_at: datetime
    received_at: datetime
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
    raw_event: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    @field_validator("vehicle_type", mode="before")
    @classmethod
    def coerce_vehicle_type(cls, val: Any) -> VehicleType:
        return normalize_vehicle_type(val.value if isinstance(val, VehicleType) else val)

    model_config = ConfigDict(from_attributes=True)

class DetectionListResponse(BaseModel):
    items: List[DetectionListItem]
    next_cursor: Optional[str] = None
    has_more: bool

class DetectionDetailResponse(DetectionListItem):
    media_urls: Dict[str, str] = Field(default_factory=dict)
    corrections: List[CorrectionRead] = Field(default_factory=list)

class DetectionCorrectionUpdate(BaseModel):
    plate: Optional[str] = None
    vehicle_type: Optional[VehicleType] = None
    load_type: Optional[LoadType] = None
    status: Optional[DetectionStatus] = None
