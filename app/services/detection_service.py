from datetime import datetime, timezone
from typing import Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.config import get_settings
from app.core.dedupe import (
    compute_detection_status,
    find_dedupe_match,
    merge_detections,
)
from app.core.latency import latency_tracker
from app.core.plate import normalize_plate, validate_plate
from app.core.serial import allocate_day_serial
from app.models.detection import Detection, LoadSource, LoadType
from app.models.gate import Gate
from app.schemas.event import EventCreate

class DetectionService:
    @staticmethod
    async def ingest_event(
        db: AsyncSession,
        gate: Gate,
        payload: EventCreate,
    ) -> Tuple[Detection, bool]:
        settings = get_settings()
        now = datetime.now(timezone.utc)

        query_filter = Detection.event_uid == payload.event_uid
        if payload.id:
            query_filter = query_filter | (Detection.id == payload.id)
        result = await db.execute(
            select(Detection).options(selectinload(Detection.media)).where(query_filter)
        )
        existing = result.scalar_one_or_none()
        if existing:
            if existing.raw_event and existing.raw_event.get("placeholder"):
                normalized_plate = normalize_plate(payload.plate_raw)
                plate_valid = validate_plate(normalized_plate)
                existing.event_uid = payload.event_uid
                existing.camera_id = payload.camera_id
                existing.captured_at = payload.captured_at
                existing.received_at = now
                existing.plate_raw = payload.plate_raw
                existing.plate = normalized_plate
                existing.plate_valid = plate_valid
                existing.plate_conf = payload.plate_conf
                existing.vehicle_type = payload.vehicle_type
                existing.vehicle_type_confidence = payload.vehicle_type_confidence
                existing.vehicle_color = payload.vehicle_color
                if payload.plate_image_key:
                    existing.plate_image_key = payload.plate_image_key
                if payload.vehicle_image_key:
                    existing.vehicle_image_key = payload.vehicle_image_key
                existing.load_type = payload.load_type or LoadType.UNKNOWN
                existing.load_conf = payload.load_conf or 0.0
                existing.clip_ref = payload.clip_ref
                existing.raw_event = payload.model_dump(mode="json")
                existing.day_serial = await allocate_day_serial(
                    db=db,
                    gate_id=gate.id,
                    captured_at=payload.captured_at,
                    timezone_str=gate.timezone,
                )
                existing.status = compute_detection_status(
                    plate_valid=plate_valid,
                    plate_conf=payload.plate_conf,
                    load_conf=payload.load_conf or 0.0,
                    settings=settings,
                )
                await db.commit()
                await db.refresh(existing)
                latency_tracker.record_event(payload.captured_at, now)
                return existing, True
            return existing, False

        normalized_plate = normalize_plate(payload.plate_raw)
        plate_valid = validate_plate(normalized_plate)

        if payload.track_id is None:
            dedupe_match = await find_dedupe_match(
                db=db,
                gate_id=gate.id,
                camera_id=payload.camera_id,
                normalized_plate=normalized_plate,
                captured_at=payload.captured_at,
                window_seconds=30,
            )
            if dedupe_match:
                merged = merge_detections(
                    target=dedupe_match,
                    plate_raw=payload.plate_raw,
                    normalized_plate=normalized_plate,
                    plate_valid=plate_valid,
                    plate_conf=payload.plate_conf,
                    vehicle_type=payload.vehicle_type,
                    vehicle_color=payload.vehicle_color,
                    load_type=payload.load_type or LoadType.UNKNOWN,
                    load_conf=payload.load_conf or 0.0,
                    settings=settings,
                )
                if payload.vehicle_type_confidence is not None:
                    merged.vehicle_type_confidence = payload.vehicle_type_confidence
                await db.commit()
                await db.refresh(merged)
                latency_tracker.record_event(payload.captured_at, now)
                return merged, False

        day_serial = await allocate_day_serial(
            db=db,
            gate_id=gate.id,
            captured_at=payload.captured_at,
            timezone_str=gate.timezone,
        )

        load_conf_val = payload.load_conf or 0.0
        status = compute_detection_status(
            plate_valid=plate_valid,
            plate_conf=payload.plate_conf,
            load_conf=load_conf_val,
            settings=settings,
        )

        import uuid as _uuid
        detection = Detection(
            id=payload.id or _uuid.uuid4(),
            event_uid=payload.event_uid,
            gate_id=gate.id,
            camera_id=payload.camera_id,
            captured_at=payload.captured_at,
            received_at=now,
            day_serial=day_serial,
            plate_raw=payload.plate_raw,
            plate=normalized_plate,
            plate_valid=plate_valid,
            plate_conf=payload.plate_conf,
            vehicle_type=payload.vehicle_type,
            vehicle_type_confidence=payload.vehicle_type_confidence,
            vehicle_color=payload.vehicle_color,
            plate_image_key=payload.plate_image_key,
            vehicle_image_key=payload.vehicle_image_key,
            load_type=payload.load_type or LoadType.UNKNOWN,
            load_conf=load_conf_val,
            load_source=LoadSource.AUTO,
            status=status,
            media_ready=False,
            clip_ref=payload.clip_ref,
            raw_event=payload.model_dump(mode="json"),
        )
        db.add(detection)
        await db.commit()
        await db.refresh(detection)

        res_loaded = await db.execute(
            select(Detection).options(selectinload(Detection.media)).where(Detection.id == detection.id)
        )
        detection = res_loaded.scalar_one()

        latency_tracker.record_event(payload.captured_at, now)
        return detection, True
