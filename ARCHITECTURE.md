# Gate ANPR Architecture

## System Overview

The backend is a FastAPI service that handles edge vehicle event ingestion, idempotent storage, gap-free daily serial numbering, signed media access, and live WebSocket dashboard updates.

## Edge-to-Cloud Flow

1. **Video Ingestion**: `scripts/edge_camera_gateway.py` reads `CAMERA_RTSP_URL` over Tailscale using RTSP over TCP (`rtsp_transport;tcp`) with reconnect backoff, or processes local video files (`--source`) and still images (`--image`).
2. **Vehicle Tracking & Plate Association**: Vehicles are detected via `edge/vehicle_tracker_adapter.py` and tracked across frames in `app/core/tracker.py`. OCR runs strictly inside each tracked vehicle bounding box, selecting the best plate read across frames and the clearest full-vehicle frame separately.
3. **Stage 1 Event (`POST /api/v1/events`)**: Sends `event_id`, `camera_id`, `captured_at`, `plate_text`, `plate_confidence`, `vehicle_type`, `vehicle_type_confidence`, `plate_image_key`, and `vehicle_image_key`.
   - Idempotent on `event_id` / `event_uid` so failed uploads can be retried safely without duplicating records.
   - Allocates `day_serial` atomically per gate/date in `daily_counters`.
4. **Stage 2 Media (`PUT /api/v1/detections/{id}/media`)**: Uploads `plate.jpg` and `vehicle.jpg` under `{camera_id}/{event_id}/plate.jpg` and `{camera_id}/{event_id}/vehicle.jpg`.

## Plate Validation & Vehicle Types

- **Normalization**: Uppercases, strips separators, and repairs common optical confusions (`O`/`0`, `I`/`1`, `Z`/`7`, `S`/`5`, `B`/`8`).
- **Formats**: Standard Indian (`^[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{4}$`) and Bharat series (`^\d{2}BH\d{4}[A-Z]{1,2}$`).
- **Vehicle Types**: Canonical labels `car`, `motorcycle`, `auto_rickshaw`, `van`, `bus`, `truck`, and `unknown`. Low-confidence or unsupported classifications resolve to `unknown`.

## Real-Time Updates & Access Control

- **WebSocket**: `/ws/live?token=<JWT>` broadcasts `detection.created`, `detection.updated`, and `health.updated` via bounded per-client queues.
- **Auth & Roles**: Argon2 password hashing, short-lived JWT access tokens, role checks (`viewer`, `reviewer`, `admin`), account lockout after repeated failures, and SHA-256 `X-API-Key` device auth.
- **Private Media Access**: Local storage URLs are signed with HMAC-SHA256 (`exp` + `sig`) and served via `/api/v1/media/{path}` with auth verification; S3 storage generates short-lived presigned URLs.
