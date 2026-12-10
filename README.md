# Gate ANPR System

Vehicle number plate recognition, tracking, and gate log dashboard built with FastAPI, SQLAlchemy, OpenCV, and React.

It pulls live RTSP video from the gate camera (or NVR) over Tailscale, tracks each passing vehicle, reads its plate across frames, classifies vehicle type (`car`, `motorcycle`, `auto_rickshaw`, `van`, `bus`, `truck`, `unknown`), saves separate plate and full-vehicle images, and displays them on the dashboard.

## Project Layout

- `app/` — FastAPI backend, SQLAlchemy models, API routes, signed media serving, WebSocket stream, seed/retention jobs
- `alembic/` — Database migrations
- `edge/` — Vehicle detector/classifier (`vehicle_tracker_adapter.py`) and optional Hikvision push receiver (`gatebox_agent.py`)
- `scripts/` — Camera RTSP/video/image ANPR worker (`edge_camera_gateway.py`), local dev runner (`dev.mjs`), continuous recorder (`continuous_recorder.py`)
- `frontend/` — React + Vite dashboard UI
- `modules/vehicle_detection_tracker/` — Vehicle color/make/model weights and labels

## Setup

Requirements: Python 3.12+ and Node.js 20+.

Clone the repository including the vehicle tracker submodule:

```bash
git clone --recurse-submodules https://github.com/fordkwd-ui/ANPR.git
cd ANPR
```

If already cloned without submodules, run:

```bash
git submodule update --init --recursive
```

Install Python and frontend dependencies (use `pip install -e ".[yolo]"` to include YOLOv8 vehicle detection, and add `ocr-linux` on Linux/Windows for Tesseract OCR; macOS uses native Apple Vision):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .

cd frontend && npm install && cd ..
```

Create `.env` from `.env.example` and set your secrets, `CAMERA_RTSP_URL`, `CAMERA_ID`, and storage settings:

```bash
cp .env.example .env
```

Apply database migrations and seed baseline accounts (`admin`, `reviewer`, `viewer`) and device key:

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m app.scripts.seed
```

The seed script prints the generated `DEVICE_API_KEY` (if not already set in `.env`) and creates default accounts including `admin` / `AdminGatePassword2026!`. Change default passwords or rotate credentials after first sign-in.

If you are upgrading an existing local `anpr.db` created before migrations were enabled:

```bash
.venv/bin/alembic stamp 0001_initial_schema
.venv/bin/alembic upgrade head
```

## Running Locally

Start both backend (`http://127.0.0.1:8000`) and Vite frontend (`http://localhost:5173`):

```bash
npm run dev
```

Rebuild the production frontend bundle (`frontend/dist/`, served by FastAPI on port `8000`):

```bash
npm run build
npm run lint
```

## Running the ANPR Worker

The worker reads `CAMERA_RTSP_URL`, `CAMERA_ID`, and `DEVICE_API_KEY` from `.env` when flags are omitted (never commit credentials or pass RTSP passwords in client config).

Live RTSP stream over Tailscale (headless):

```bash
.venv/bin/python scripts/edge_camera_gateway.py --headless --backend http://127.0.0.1:8000
```

Test with a recorded video clip or still image:

```bash
.venv/bin/python scripts/edge_camera_gateway.py --source /path/to/clip.mp4 --headless
.venv/bin/python scripts/edge_camera_gateway.py --image /path/to/vehicle.jpg
```

Send a simulated test pass:

```bash
.venv/bin/python scripts/edge_camera_gateway.py --plate CG07CU8073
```

## Configuration

| Variable | Default | Notes |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite+aiosqlite:///./anpr.db` | Database connection URL |
| `JWT_SECRET` | — | Signing secret for JWT auth and signed media URLs |
| `DEVICE_API_KEY` | — | Shared `X-API-Key` for edge workers |
| `CAMERA_RTSP_URL` | `""` | Gate camera / NVR RTSP URL over Tailscale |
| `CAMERA_ID` | `cam-a-anpr` | Logical camera identifier used in storage paths |
| `STORAGE_DRIVER` | `local` | `local` or `s3` |
| `STORAGE_LOCAL_DIR` | `./media_storage` | Local directory for saved images when using `local` |
| `PRESIGNED_URL_EXPIRE_SECONDS` | `3600` | Signed media URL lifetime in seconds |
| `S3_ENDPOINT_URL` | `""` | S3-compatible endpoint when `STORAGE_DRIVER=s3` |
| `S3_ACCESS_KEY` | `""` | S3 access key |
| `S3_SECRET_KEY` | `""` | S3 secret key |
| `S3_BUCKET_NAME` | `anpr-media` | Private object storage bucket |
| `S3_REGION` | `auto` | S3 region |
| `S3_PUBLIC_URL` | `""` | Optional base URL override for public object endpoints |
| `DEFAULT_TIMEZONE` | `Asia/Kolkata` | Timezone for daily pass serial counters |
| `CORS_ORIGINS` | `["*"]` | Allowed frontend origins |

## API Overview

Edge calls use `X-API-Key`; dashboard calls use `Authorization: Bearer <JWT>`.

- `POST /api/v1/events` — Stage 1 event ingestion (idempotent by `event_id` / `event_uid`)
- `PUT /api/v1/detections/{id}/media` — Stage 2 image upload (`plate` and `vehicle`, stored at `{camera_id}/{event_id}/plate.jpg` and `{camera_id}/{event_id}/vehicle.jpg`)
- `POST /api/v1/events/capture` — Direct photo upload + OCR + vehicle/plate image generation
- `POST /api/v1/events/camera-push` — Smart camera JSON/XML/multipart webhook
- `POST /api/v1/events/simulate` — Demo pass trigger from dashboard
- `POST /api/v1/heartbeat` — Edge camera health status update
- `GET /api/v1/detections` — List/filter detections (`plate`, `vehicle_type`, `load_type`, `status`, date range)
- `PATCH /api/v1/detections/{id}` — Manual correction/verification (logged to `corrections`)
- `GET /api/v1/detections/export.csv` — CSV export (`reviewer` / `admin`)
- `GET /api/v1/media/{file_path}` — Authorized / HMAC-signed local image access
- `GET /api/v1/recordings` — List and stream local continuous MP4 segments
- `WS /ws/live?token=<JWT>` — Live detection and health updates
