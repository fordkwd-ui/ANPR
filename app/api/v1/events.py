import os
import re
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.config import get_settings
from app.core.dedupe import compute_detection_status
from app.core.dependencies import get_current_actor, get_current_device
from app.core.ocr_helper import process_mobile_photo_capture
from app.core.plate import normalize_plate, validate_plate
from app.db.session import get_db
from app.models.detection import (
    Detection,
    DetectionStatus,
    LoadSource,
    LoadType,
    Media,
    MediaKind,
    VehicleType,
    normalize_vehicle_type,
)
from app.models.gate import Device, Gate
from app.models.user import User
from app.schemas.event import DetectionRead, EventCreate, LateLoadUpdate
from app.services.detection_service import DetectionService
from app.services.storage import get_storage
from app.services.storage.base import StorageDriver

router = APIRouter(tags=["Gate Box Ingestion"])


def _safe_key_part(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", (value or "").strip()).strip("._")
    return cleaned or fallback


def build_media_object_key(camera_id: str, event_id: str, image_name: str, ext: str = ".jpg") -> str:
    cam_part = _safe_key_part(camera_id, "camera")
    evt_part = _safe_key_part(event_id, "event")
    clean_ext = ext if ext.startswith(".") else f".{ext}"
    return f"{cam_part}/{evt_part}/{image_name}{clean_ext}"


async def _upsert_media_record(
    db: AsyncSession,
    detection: Detection,
    kind: MediaKind,
    object_key: str,
    bytes_saved: int,
    now: datetime,
) -> None:
    media_stmt = select(Media).where(
        Media.detection_id == detection.id,
        Media.kind == kind,
    )
    media_res = await db.execute(media_stmt)
    media_row = media_res.scalar_one_or_none()
    if media_row:
        media_row.object_key = object_key
        media_row.bytes = bytes_saved
    else:
        db.add(
            Media(
                detection_id=detection.id,
                kind=kind,
                object_key=object_key,
                bytes=bytes_saved,
                created_at=now,
            )
        )
    if kind == MediaKind.PLATE:
        detection.plate_image_key = object_key
    elif kind == MediaKind.SCENE:
        detection.vehicle_image_key = object_key


async def _build_signed_thumbnails(
    detection: Detection,
    storage: StorageDriver,
    expire_seconds: int,
) -> Dict[str, str]:
    thumb_map: Dict[str, str] = {}
    for m in detection.media:
        if m.object_key:
            url = await storage.get_url(m.object_key, expire_seconds=expire_seconds)
            thumb_map[m.kind.value] = url
            if m.kind == MediaKind.SCENE:
                thumb_map["vehicle"] = url
    if detection.plate_image_key and "plate" not in thumb_map:
        thumb_map["plate"] = await storage.get_url(detection.plate_image_key, expire_seconds=expire_seconds)
    if detection.vehicle_image_key and "vehicle" not in thumb_map:
        url = await storage.get_url(detection.vehicle_image_key, expire_seconds=expire_seconds)
        thumb_map["vehicle"] = url
        thumb_map.setdefault("scene", url)
    return thumb_map


@router.post(
    "/events",
    response_model=DetectionRead,
    status_code=status.HTTP_200_OK,
    summary="Stage 1 Edge Event Ingestion",
)
async def post_event(
    payload: EventCreate,
    device: Device = Depends(get_current_device),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Gate).where(Gate.id == device.gate_id)
    result = await db.execute(stmt)
    gate = result.scalar_one()

    detection, _ = await DetectionService.ingest_event(db, gate, payload)
    read_data = DetectionRead.model_validate(detection)

    from app.services.websocket import broadcaster
    await broadcaster.broadcast("detection.created", read_data.model_dump(mode="json"))

    return read_data


@router.post(
    "/events/capture",
    response_model=DetectionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Direct Mobile / Edge Camera Photo Ingestion & Processing",
)
async def capture_event_photo(
    photo: UploadFile = File(..., description="High-resolution vehicle photo from mobile camera or edge camera"),
    cargo_photo: Optional[UploadFile] = File(None, description="Optional cargo bed or rear snapshot"),
    plate: Optional[str] = Form(None, description="Optional manual license plate number override"),
    vehicle_type: Optional[str] = Form(None, description="Optional vehicle class"),
    vehicle_color: Optional[str] = Form(None, description="Optional vehicle color"),
    load_type: Optional[str] = Form(None, description="Optional cargo classification"),
    speed_kph: Optional[float] = Form(0.0),
    direction: Optional[str] = Form("Ingress (Entry)"),
    actor: Tuple[Optional[Device], Optional[User]] = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
    storage: StorageDriver = Depends(get_storage),
):
    settings = get_settings()
    device, _user = actor
    gate_id = device.gate_id if device else 1
    stmt = select(Gate).where(Gate.id == gate_id)
    result = await db.execute(stmt)
    gate = result.scalar_one_or_none()
    if not gate:
        stmt_any = select(Gate).limit(1)
        res_any = await db.execute(stmt_any)
        gate = res_any.scalar_one_or_none()
    if not gate:
        gate = Gate(name="Sector 01 Main Gate", timezone="Asia/Kolkata")
        db.add(gate)
        await db.flush()

    photo_bytes = await photo.read()
    if not photo_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded photo is empty")

    cargo_bytes = await cargo_photo.read() if cargo_photo else None

    processed = process_mobile_photo_capture(
        photo_bytes=photo_bytes,
        user_plate=plate,
        cargo_bytes=cargo_bytes,
        user_vehicle_type=vehicle_type,
        user_load_type=load_type,
        user_color=vehicle_color,
    )

    now = datetime.now(timezone.utc)
    event_uid = f"mob-{uuid.uuid4().hex[:12]}"
    camera_id = "cam-mobile-1" if not device else "cam-edge"

    payload = EventCreate(
        event_uid=event_uid,
        camera_id=camera_id,
        captured_at=now,
        plate_raw=processed["plate_raw"],
        plate_conf=processed["plate_conf"],
        vehicle_type=normalize_vehicle_type(processed["vehicle_type"].value if hasattr(processed["vehicle_type"], "value") else processed["vehicle_type"]),
        vehicle_type_confidence=processed.get("vehicle_type_confidence"),
        vehicle_color=processed["vehicle_color"],
        load_type=processed["load_type"],
        load_conf=0.95,
        speed_kph=speed_kph or 0.0,
        direction=direction or "Ingress (Entry)",
        speed_reliability=1.0,
        track_id=event_uid,
    )

    detection, _ = await DetectionService.ingest_event(db, gate, payload)

    obj_key_plate = build_media_object_key(detection.camera_id, detection.event_uid, "plate", ".jpg")
    obj_key_vehicle = build_media_object_key(detection.camera_id, detection.event_uid, "vehicle", ".jpg")

    b_plate = await storage.save_file(obj_key_plate, processed["plate_bytes"], "image/jpeg")
    b_scene = await storage.save_file(obj_key_vehicle, processed["scene_bytes"], "image/jpeg")

    await _upsert_media_record(db, detection, MediaKind.PLATE, obj_key_plate, b_plate, now)
    await _upsert_media_record(db, detection, MediaKind.SCENE, obj_key_vehicle, b_scene, now)

    if cargo_bytes:
        obj_key_cargo = build_media_object_key(detection.camera_id, detection.event_uid, "cargo", ".jpg")
        b_cargo = await storage.save_file(obj_key_cargo, processed["cargo_bytes"], "image/jpeg")
        await _upsert_media_record(db, detection, MediaKind.LOAD_THUMB, obj_key_cargo, b_cargo, now)

    detection.media_ready = True
    detection.updated_at = now
    await db.commit()
    res_det = await db.execute(
        select(Detection).options(selectinload(Detection.media)).where(Detection.id == detection.id)
    )
    detection = res_det.scalar_one()

    read_data = DetectionRead.model_validate(detection)
    read_data.thumbnails = await _build_signed_thumbnails(
        detection, storage, settings.PRESIGNED_URL_EXPIRE_SECONDS
    )

    from app.services.websocket import broadcaster
    await broadcaster.broadcast("detection.created", read_data.model_dump(mode="json"))
    await broadcaster.broadcast("detection.updated", read_data.model_dump(mode="json"))

    return read_data


_sim_cycle_index = 0


@router.post(
    "/events/simulate",
    response_model=DetectionRead,
    status_code=status.HTTP_200_OK,
    summary="Simulate edge vehicle crossing for instant live demo",
)
async def post_simulate_event(
    db: AsyncSession = Depends(get_db),
    storage: StorageDriver = Depends(get_storage),
):
    global _sim_cycle_index
    settings = get_settings()
    stmt = select(Gate).limit(1)
    result = await db.execute(stmt)
    gate = result.scalar_one_or_none()

    if not gate:
        gate = Gate(name="Pine Valley Forest Gate", timezone="Asia/Kolkata")
        db.add(gate)
        await db.commit()
        await db.refresh(gate)

    sample_profiles = [
        {
            "plate": "KA 05 MN 4821",
            "vehicle_type": VehicleType.TRUCK,
            "vehicle_type_confidence": 0.94,
            "color": "yellow",
            "make": "Tata",
            "model": "Prima 4028.S",
            "load_type": LoadType.TIMBER_LOGS,
            "load_conf": 0.95,
            "speed_kph": 0.0,
            "direction": "Stationary (Gate)",
        },
        {
            "plate": "MH 12 AB 9988",
            "vehicle_type": VehicleType.CAR,
            "vehicle_type_confidence": 0.95,
            "color": "silver",
            "make": "Toyota",
            "model": "Innova",
            "load_type": LoadType.EMPTY,
            "load_conf": 1.0,
            "speed_kph": 0.0,
            "direction": "Stationary (Gate)",
        },
    ]

    profile = sample_profiles[_sim_cycle_index % len(sample_profiles)]
    _sim_cycle_index += 1
    sim_uid = f"sim-{uuid.uuid4()}"

    payload = EventCreate(
        event_uid=sim_uid,
        camera_id="cam_a_anpr_4k",
        captured_at=datetime.now(timezone.utc),
        plate_raw=profile["plate"],
        plate_conf=1.00,
        vehicle_type=profile["vehicle_type"],
        vehicle_type_confidence=profile["vehicle_type_confidence"],
        vehicle_color=profile["color"],
        vehicle_make=profile["make"],
        vehicle_model=profile["model"],
        speed_kph=profile["speed_kph"],
        direction=profile["direction"],
        speed_reliability=1.0,
        load_type=profile["load_type"],
        load_conf=profile["load_conf"],
        track_id=sim_uid,
    )

    detection, _ = await DetectionService.ingest_event(db, gate, payload)

    read_data = DetectionRead.model_validate(detection)
    read_data.thumbnails = await _build_signed_thumbnails(
        detection, storage, settings.PRESIGNED_URL_EXPIRE_SECONDS
    )

    from app.services.websocket import broadcaster
    await broadcaster.broadcast("detection.created", read_data.model_dump(mode="json"))

    return read_data


def _parse_camera_xml(xml_text: str) -> Tuple[str, float]:
    plate_raw = ""
    speed_kph = 0.0
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(xml_text)
        for elem in root.iter():
            tag = elem.tag.lower()
            if ("licenseplate" in tag or "platenumber" in tag or "plate" in tag) and elem.text:
                plate_raw = elem.text.strip()
            elif "speed" in tag and elem.text:
                try:
                    speed_kph = float(elem.text.strip())
                except ValueError:
                    pass
    except Exception:
        pass
    return plate_raw, speed_kph


def _parse_camera_json(json_text: str) -> str:
    try:
        import json
        j = json.loads(json_text)
        for k in ("plate", "licensePlate", "PlateNumber", "plate_number"):
            if k in j:
                return str(j[k]).strip()
    except Exception:
        pass
    return ""


@router.post(
    "/events/camera-push",
    response_model=DetectionRead,
    status_code=status.HTTP_200_OK,
    summary="Direct Smart Camera ANPR Ingestion (Hikvision / Dahua / Generic Smart ANPR)",
)
async def post_camera_push(
    request: Request,
    device: Device = Depends(get_current_device),
    db: AsyncSession = Depends(get_db),
    storage: StorageDriver = Depends(get_storage),
):
    settings = get_settings()
    stmt = select(Gate).where(Gate.id == device.gate_id)
    result = await db.execute(stmt)
    gate = result.scalar_one()

    now = datetime.now(timezone.utc)
    content_type = request.headers.get("content-type", "")

    plate_raw = ""
    plate_conf = 0.95
    speed_kph = 0.0
    v_type = VehicleType.UNKNOWN
    v_color = None
    plate_bytes = None
    scene_bytes = None

    if "multipart" in content_type or "form" in content_type:
        form = await request.form()
        for key, value in form.items():
            if hasattr(value, "read") and hasattr(value, "filename"):
                fname = (value.filename or "").lower()
                field = key.lower()
                data = await value.read()
                if "plate" in field or "plate" in fname:
                    plate_bytes = data
                elif "scene" in field or "vehicle" in field or "detection" in field or fname.endswith((".jpg", ".jpeg", ".png")):
                    scene_bytes = data
                elif fname.endswith(".xml") or "xml" in field:
                    parsed_plate, parsed_speed = _parse_camera_xml(data.decode("utf-8", errors="ignore"))
                    if parsed_plate:
                        plate_raw = parsed_plate
                    if parsed_speed:
                        speed_kph = parsed_speed
                elif fname.endswith(".json") or "json" in field:
                    parsed_plate = _parse_camera_json(data.decode("utf-8", errors="ignore"))
                    if parsed_plate:
                        plate_raw = parsed_plate
            elif isinstance(value, str):
                val_str = value.strip()
                if val_str.startswith("<"):
                    parsed_plate, parsed_speed = _parse_camera_xml(val_str)
                    if parsed_plate:
                        plate_raw = parsed_plate
                    if parsed_speed:
                        speed_kph = parsed_speed
                elif val_str.startswith("{"):
                    parsed_plate = _parse_camera_json(val_str)
                    if parsed_plate:
                        plate_raw = parsed_plate
    elif "json" in content_type:
        try:
            body = await request.json()
            if isinstance(body, dict):
                for k in ("plate", "licensePlate", "PlateNumber", "plate_raw", "plate_number", "plate_text"):
                    if k in body:
                        plate_raw = str(body[k]).strip()
                        break
                if "speed" in body:
                    try:
                        speed_kph = float(body["speed"])
                    except (ValueError, TypeError):
                        pass
                if "confidence" in body:
                    try:
                        plate_conf = float(body["confidence"])
                    except (ValueError, TypeError):
                        pass
                if "vehicle_type" in body:
                    v_type = normalize_vehicle_type(body["vehicle_type"])
        except Exception:
            pass

    if not plate_raw or not validate_plate(normalize_plate(plate_raw)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid license plate is required.",
        )

    event_uid = f"cam-{uuid.uuid4().hex[:12]}"
    payload = EventCreate(
        event_uid=event_uid,
        camera_id="smart-cam-a",
        captured_at=now,
        plate_raw=plate_raw,
        plate_conf=plate_conf,
        vehicle_type=v_type,
        vehicle_color=v_color,
        speed_kph=speed_kph,
        direction="Ingress (Entry)",
        speed_reliability=1.0,
    )

    detection, _ = await DetectionService.ingest_event(db, gate, payload)

    saved_kinds = []
    if plate_bytes:
        obj_key = build_media_object_key(detection.camera_id, detection.event_uid, "plate", ".jpg")
        bytes_saved = await storage.save_file(obj_key, plate_bytes, "image/jpeg")
        await _upsert_media_record(db, detection, MediaKind.PLATE, obj_key, bytes_saved, now)
        saved_kinds.append("plate")
    if scene_bytes:
        obj_key = build_media_object_key(detection.camera_id, detection.event_uid, "vehicle", ".jpg")
        bytes_saved = await storage.save_file(obj_key, scene_bytes, "image/jpeg")
        await _upsert_media_record(db, detection, MediaKind.SCENE, obj_key, bytes_saved, now)
        saved_kinds.append("vehicle")

    if saved_kinds:
        detection.media_ready = True
        await db.commit()
        res_det = await db.execute(
            select(Detection).options(selectinload(Detection.media)).where(Detection.id == detection.id)
        )
        detection = res_det.scalar_one()

    read_data = DetectionRead.model_validate(detection)
    read_data.thumbnails = await _build_signed_thumbnails(
        detection, storage, settings.PRESIGNED_URL_EXPIRE_SECONDS
    )

    from app.services.websocket import broadcaster
    await broadcaster.broadcast("detection.created", read_data.model_dump(mode="json"))

    return read_data


@router.put(
    "/detections/{detection_id}/media",
    status_code=status.HTTP_200_OK,
    summary="Stage 2 Edge Multipart Media Upload",
)
async def upload_detection_media(
    detection_id: str,
    plate: Optional[UploadFile] = File(None),
    vehicle: Optional[UploadFile] = File(None),
    scene: Optional[UploadFile] = File(None),
    load_thumb: Optional[UploadFile] = File(None),
    load_full: Optional[UploadFile] = File(None),
    device: Device = Depends(get_current_device),
    db: AsyncSession = Depends(get_db),
    storage: StorageDriver = Depends(get_storage),
):
    settings = get_settings()
    now = datetime.now(timezone.utc)

    parsed_uuid: Optional[uuid.UUID] = None
    try:
        parsed_uuid = uuid.UUID(detection_id)
    except ValueError:
        parsed_uuid = None

    if parsed_uuid is not None:
        stmt = (
            select(Detection)
            .options(selectinload(Detection.media))
            .where((Detection.id == parsed_uuid) | (Detection.event_uid == detection_id))
        )
    else:
        stmt = (
            select(Detection)
            .options(selectinload(Detection.media))
            .where(Detection.event_uid == detection_id)
        )
    result = await db.execute(stmt)
    detection = result.scalar_one_or_none()

    if not detection:
        det_uuid = parsed_uuid or uuid.uuid4()
        evt_uid = detection_id if parsed_uuid is None else f"pending-{det_uuid}"
        detection = Detection(
            id=det_uuid,
            event_uid=evt_uid,
            gate_id=device.gate_id,
            camera_id=settings.CAMERA_ID,
            captured_at=now,
            received_at=now,
            day_serial=0,
            plate_raw="PENDING",
            plate="PENDING",
            plate_valid=False,
            plate_conf=0.0,
            vehicle_type=VehicleType.UNKNOWN,
            load_type=LoadType.UNKNOWN,
            load_conf=0.0,
            load_source=LoadSource.AUTO,
            status=DetectionStatus.NEEDS_REVIEW,
            media_ready=False,
            raw_event={"placeholder": True},
        )
        db.add(detection)
        await db.flush()

    vehicle_upload = vehicle or scene
    files_to_process = [
        (plate, MediaKind.PLATE, "plate"),
        (vehicle_upload, MediaKind.SCENE, "vehicle"),
        (load_thumb, MediaKind.LOAD_THUMB, "load_thumb"),
        (load_full, MediaKind.LOAD_FULL, "load_full"),
    ]

    saved_kinds: List[str] = []
    for upload_file, kind, image_name in files_to_process:
        if upload_file is not None:
            content = await upload_file.read()
            if content:
                filename = upload_file.filename or f"{image_name}.jpg"
                ext = os.path.splitext(filename)[1] or ".jpg"
                object_key = build_media_object_key(detection.camera_id, detection.event_uid, image_name, ext)
                content_type = upload_file.content_type or "image/jpeg"
                bytes_saved = await storage.save_file(object_key, content, content_type)
                await _upsert_media_record(db, detection, kind, object_key, bytes_saved, now)
                saved_kinds.append(image_name)

    if saved_kinds:
        detection.media_ready = True
    detection.updated_at = now
    await db.commit()

    res_det = await db.execute(
        select(Detection).options(selectinload(Detection.media)).where(Detection.id == detection.id)
    )
    detection = res_det.scalar_one()

    thumbnails = await _build_signed_thumbnails(
        detection, storage, settings.PRESIGNED_URL_EXPIRE_SECONDS
    )

    from app.services.websocket import broadcaster
    await broadcaster.broadcast("detection.updated", {
        "id": str(detection.id),
        "event_id": detection.event_uid,
        "media_ready": detection.media_ready,
        "saved_media": saved_kinds,
        "plate_image_key": detection.resolved_plate_image_key,
        "vehicle_image_key": detection.resolved_vehicle_image_key,
        "thumbnails": thumbnails,
    })

    return {
        "detection_id": str(detection.id),
        "event_id": detection.event_uid,
        "media_ready": detection.media_ready,
        "saved_media": saved_kinds,
        "plate_image_key": detection.resolved_plate_image_key,
        "vehicle_image_key": detection.resolved_vehicle_image_key,
        "thumbnails": thumbnails,
    }


@router.patch(
    "/detections/{detection_id}/load",
    response_model=DetectionRead,
    summary="Late Load Classifier Result",
)
async def update_late_load(
    detection_id: uuid.UUID,
    payload: LateLoadUpdate,
    device: Device = Depends(get_current_device),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    stmt = select(Detection).options(selectinload(Detection.media)).where(Detection.id == detection_id)
    result = await db.execute(stmt)
    detection = result.scalar_one_or_none()
    if not detection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Detection not found")

    detection.load_type = payload.load_type
    detection.load_conf = payload.load_conf
    detection.status = compute_detection_status(
        plate_valid=detection.plate_valid,
        plate_conf=detection.plate_conf,
        load_conf=payload.load_conf,
        settings=settings,
    )
    detection.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(detection)

    read_data = DetectionRead.model_validate(detection)
    from app.services.websocket import broadcaster
    await broadcaster.broadcast("detection.updated", read_data.model_dump(mode="json"))

    return read_data
