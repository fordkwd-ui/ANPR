# Camera-Free Demo Guide

Run a two-minute demonstration of the ANPR Gate Monitor on any laptop without a live camera, RTSP stream, or production database access.

## Sample Data & Camera Scope

- **What runs without a camera (`DEMO_MODE=true`)**:
  - Uses an isolated SQLite database (`anpr_demo.db`) and isolated local media folder (`media_storage_demo/`), leaving production `anpr.db` and `media_storage/` untouched.
  - Generates **synthetic sample passes** (`ZZ01DM1001`, `ZZ02DM2048`, `ZZ03DM3072`, `ZZ04DM4096`) with Pillow-rendered synthetic plate and vehicle JPEG images (`camera_id="demo-simulator"`), badged as **SAMPLE DATA** in the UI.
  - Restricted to **Admin** users while `DEMO_MODE=true`. When `DEMO_MODE=false` (default), the demo endpoint returns HTTP `403` and the **Sample Pass** button is hidden.
- **What still requires a real camera or field test**:
  - Pulling live video from the CX Plus 4 MP camera/NVR (`CAMERA_RTSP_URL` over Tailscale) via `scripts/edge_camera_gateway.py --headless`.
  - Real-world YOLOv8 vehicle detection (`yolov8n.pt`) and Apple Vision / Tesseract OCR under site lighting and motion.
  - Private S3 uploads and presigned URLs if `STORAGE_DRIVER=s3` is enabled.

---

## Clean-Clone Setup Commands

```bash
git clone --recurse-submodules -b demo-prep https://github.com/fordkwd-ui/ANPR.git
cd ANPR

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

npm --prefix frontend install
npm --prefix frontend run build
```

Set demo environment variables (use a strong random `JWT_SECRET`, minimum 32 characters):

```bash
export DEMO_MODE=true
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DEMO_ADMIN_PASSWORD="ReplaceWithStrongDemoPassword123!"
```

Run database migrations and bootstrap the demo admin user (writes to `anpr_demo.db`):

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m app.scripts.seed --username admin --role admin --password-env DEMO_ADMIN_PASSWORD
```

Start the server (serves both API and built UI on port `8000`):

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

---

## Two-Minute Walkthrough

1. **Sign In**
   - Notice the amber banner on the sign-in card confirming **DEMO MODE ACTIVE — Isolated demo database & synthetic data**.
   - Sign in with `admin` and the `DEMO_ADMIN_PASSWORD` you set above.
2. **Generate a Sample Pass**
   - In the top bar, verify the **DEMO MODE** badge and click **Sample Pass** (only visible to Admins in demo mode).
   - A synthetic pass (for example, `ZZ01DM1001` or `ZZ02DM2048`) is created with generated **Plate Image** and **Full Vehicle Image** thumbnails and appears live via WebSocket.
3. **Find & Inspect It in the Gate Log**
   - Locate the new row under **Live (24h)** tagged **SAMPLE DATA**.
   - Use the plate search input (`ZZ01`) or the **Vehicle Type** dropdown (`Car`, `Truck`, etc.) to filter.
   - Click the **Dossier** (document icon) button to inspect both **Plate Image** and **Full Vehicle Image**, and click either image to open the full-screen zoom modal.
4. **Correct the Record**
   - Click the **Edit** (pencil) button on the row.
   - Change the plate (e.g., to `ZZ99DM8888`) or vehicle type and click **Save Changes**.
   - Confirm the row updates to the corrected plate and `Corrected` badge (an audit record is stored in `corrections`).
5. **Export CSV**
   - Click **Export CSV** in the toolbar to download `detections_export.csv` containing `event_id`, `plate_text`, `vehicle_type`, `plate_image_key`, `vehicle_image_key`, and your corrected value.
   - *(Role note: `admin` and `reviewer` accounts can export CSV; `viewer` accounts are denied with HTTP `403`.)*

When finished, stop the server (`Ctrl+C`) and optionally delete `anpr_demo.db` and `media_storage_demo/` — production data remains completely separate.
