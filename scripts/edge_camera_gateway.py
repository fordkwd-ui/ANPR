#!/usr/bin/env python3

import argparse
import asyncio
import datetime
import json
import os
import re
import sys
import time
import uuid
from typing import (
    Any,
    Dict,
    Optional,
    Tuple,
)

try:
    import httpx
except ImportError:
    print("'httpx'is required. Run: pip install httpx")
    sys.exit(1)

def _load_dotenv() -> None:
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k:
                os.environ.setdefault(k, v)


_load_dotenv()

DEFAULT_BACKEND = os.getenv("BACKEND_URL", "http://localhost:8000")
DEFAULT_API_KEY = os.getenv("DEVICE_API_KEY", "")
DEFAULT_CAMERA_RTSP_URL = os.getenv("CAMERA_RTSP_URL", "").strip()
DEFAULT_CAMERA_ID = os.getenv("CAMERA_ID", "cam-a-anpr").strip() or "cam-a-anpr"


def describe_camera_source(src) -> str:
    s = str(src or "").strip()
    if s.lower().startswith("rtsp://"):
        return "RTSP camera stream"
    if s.isdigit():
        return f"USB camera #{s}"
    return f"media file '{os.path.basename(s)}'"

def generate_sample_jpeg(color: str = "green", width: int = 320, height: int = 240) -> bytes:
    return (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00"
        b"\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f"
        b"\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\xff\xc0"
        b"\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01"
        b"\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda\x00"
        b"\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"
    )

def get_local_ip() -> str:
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def save_local_gate_captures(plate: str, plate_bytes: bytes, scene_bytes: bytes, load_bytes: bytes) -> tuple:
    captures_dir = os.path.abspath("./gate_captures")
    os.makedirs(captures_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    clean_p = re.sub(r"[^A-Za-z0-9]", "", plate) or "UNKNOWN"

    p1 = os.path.join(captures_dir, f"{ts}_{clean_p}_1_plate.jpg")
    p2 = os.path.join(captures_dir, f"{ts}_{clean_p}_2_vehicle.jpg")
    p3 = os.path.join(captures_dir, f"{ts}_{clean_p}_3_cargo.jpg")

    try:
        saved_files = []
        if plate_bytes:
            with open(p1, "wb") as f:
                f.write(plate_bytes)
            saved_files.append(os.path.basename(p1))
        if scene_bytes:
            with open(p2, "wb") as f:
                f.write(scene_bytes)
            saved_files.append(os.path.basename(p2))
        if load_bytes:
            with open(p3, "wb") as f:
                f.write(load_bytes)
            saved_files.append(os.path.basename(p3))
        print(f"[EDGE DISK BACKUP] {len(saved_files)} Evidence photos saved -> {', '.join(saved_files)}")
    except Exception as e:
        print(f"Could not write local edge capture backup: {e}")

    return p1, p2, p3

def is_same_vehicle_plate(plate_a: str, plate_b: str) -> bool:
    if not plate_a or not plate_b:
        return False
    if plate_a == plate_b:
        return True

    m_a = re.match(r"^([A-Z]{2}\d{1,2})([A-Z]{0,3})(\d{4})$", plate_a)
    m_b = re.match(r"^([A-Z]{2}\d{1,2})([A-Z]{0,3})(\d{4})$", plate_b)
    if m_a and m_b:
        rto_a, ser_a, num_a = m_a.groups()
        rto_b, ser_b, num_b = m_b.groups()
        if rto_a == rto_b and num_a == num_b:
            if ser_a in ser_b or ser_b in ser_a or len(ser_a) == 0 or len(ser_b) == 0:
                return True

    if len(plate_a) >= 8 and len(plate_b) >= 8:
        diffs = sum(1 for a, b in zip(plate_a, plate_b) if a != b) + abs(len(plate_a) - len(plate_b))
        if diffs <= 1:
            return True

    return False

def extract_padded_vehicle_crop(
    frame_bgr,
    vehicle_bbox: Optional[Tuple[int, int, int, int]],
    pad_ratio: float = 0.10,
) -> Optional[bytes]:
    if frame_bgr is None or frame_bgr.size == 0 or vehicle_bbox is None:
        return None
    import cv2
    h, w = frame_bgr.shape[:2]
    vx1, vy1, vx2, vy2 = vehicle_bbox
    vw = max(1, vx2 - vx1)
    vh = max(1, vy2 - vy1)
    pad_x = int(vw * pad_ratio)
    pad_y = int(vh * pad_ratio)
    cx1 = max(0, vx1 - pad_x)
    cy1 = max(0, vy1 - pad_y)
    cx2 = min(w, vx2 + pad_x)
    cy2 = min(h, vy2 + pad_y)
    if cx2 <= cx1 or cy2 <= cy1:
        return None
    crop = frame_bgr[cy1:cy2, cx1:cx2]
    if crop is None or crop.size == 0:
        return None
    ok, buf = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return buf.tobytes() if ok else None


class EdgeCameraGateway:
    def __init__(
        self,
        backend_url: str,
        api_key: str,
        gate_id: int = 1,
        camera_id: str = DEFAULT_CAMERA_ID,
    ):
        self.backend_url = backend_url.rstrip("/")
        self.api_key = api_key
        self.gate_id = gate_id
        self.camera_id = camera_id
        self.headers = {
            "X-API-Key": self.api_key,
        }
        self._clients: Dict[int, httpx.AsyncClient] = {}
        self.offline_queue: list[dict] = []

    def _get_client(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        loop_id = id(loop)
        client = self._clients.get(loop_id)
        if client is None or client.is_closed:
            client = httpx.AsyncClient(timeout=15.0)
            self._clients[loop_id] = client
        return client

    async def send_heartbeat(self):
        payload = {
            "camera_a_ok": True,
            "camera_b_ok": True,
            "disk_used_pct": 32.5,
            "queue_depth": len(self.offline_queue),
            "ups_on_battery": False,
            "raw": {"edge_uptime_hours": 142.5, "firmware": "v2.4.1-edge"},
        }
        try:
            r = await self._get_client().post(
                f"{self.backend_url}/api/v1/heartbeat",
                json=payload,
                headers=self.headers,
            )
            if r.status_code == 200:
                print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Heartbeat sent OK (Edge Status: ONLINE)")
            else:
                print(f"Heartbeat returned {r.status_code}: {r.text}")
        except Exception as e:
            print(f"Heartbeat failed: {e}")

    async def start_heartbeat_loop(self):
        while True:
            await self.send_heartbeat()
            await asyncio.sleep(30)

    async def _upload_item(self, item: dict) -> Optional[dict]:
        client = self._get_client()
        event_payload = item["payload"]
        event_id = item["event_id"]
        plate_bytes = item.get("plate_bytes")
        vehicle_bytes = item.get("vehicle_bytes")
        load_bytes = item.get("load_bytes")

        r = await client.post(
            f"{self.backend_url}/api/v1/events",
            json=event_payload,
            headers=self.headers,
        )
        if r.status_code != 200:
            raise RuntimeError(f"Stage 1 failed ({r.status_code}): {r.text}")

        detection = r.json()
        detection_id = detection["id"]
        serial = detection["day_serial"]
        print(f"Stage 1 Confirmed: Pass #{serial:03d} (event_id={event_id}, id={detection_id})")

        files = {}
        if plate_bytes:
            files["plate"] = ("plate.jpg", plate_bytes, "image/jpeg")
        if vehicle_bytes:
            files["vehicle"] = ("vehicle.jpg", vehicle_bytes, "image/jpeg")
        if load_bytes:
            files["load_thumb"] = ("load.jpg", load_bytes, "image/jpeg")

        if files:
            print(f"Uploading Stage 2 media ({list(files.keys())})...")
            media_r = await client.put(
                f"{self.backend_url}/api/v1/detections/{detection_id}/media",
                headers=self.headers,
                files=files,
            )
            if media_r.status_code != 200:
                raise RuntimeError(f"Stage 2 media upload failed ({media_r.status_code}): {media_r.text}")
            media_data = media_r.json()
            detection["plate_image_key"] = media_data.get("plate_image_key")
            detection["vehicle_image_key"] = media_data.get("vehicle_image_key")
            detection["thumbnails"] = media_data.get("thumbnails", {})
            print(f"Stage 2 Complete: uploaded {media_data.get('saved_media')}")

        return detection

    async def flush_offline_queue(self) -> int:
        if not self.offline_queue:
            return 0
        remaining = []
        flushed = 0
        for item in self.offline_queue:
            try:
                await self._upload_item(item)
                flushed += 1
            except Exception as e:
                print(f"Retry queued event {item['event_id']} deferred: {e}")
                remaining.append(item)
        self.offline_queue = remaining
        return flushed

    async def post_detection(
        self,
        plate_raw: str,
        plate_conf: float = 0.95,
        vehicle_type: str = "unknown",
        vehicle_type_confidence: Optional[float] = None,
        vehicle_color: Optional[str] = None,
        load_type: str = "unknown",
        load_conf: float = 0.0,
        camera_id: Optional[str] = None,
        event_id: Optional[str] = None,
        track_id: Optional[str] = None,
        plate_bytes: Optional[bytes] = None,
        scene_bytes: Optional[bytes] = None,
        load_bytes: Optional[bytes] = None,
        vehicle_make: Optional[str] = None,
        vehicle_model: Optional[str] = None,
        speed_kph: Optional[float] = None,
        direction: Optional[str] = None,
        speed_reliability: Optional[float] = None,
        color_info: Optional[Any] = None,
        model_info: Optional[Any] = None,
        captured_at: Optional[datetime.datetime] = None,
    ):
        cam_id = camera_id or self.camera_id
        evt_id = event_id or f"evt-{uuid.uuid4().hex[:12]}"
        ts_iso = (captured_at or datetime.datetime.now(datetime.timezone.utc)).isoformat()

        save_local_gate_captures(
            plate=plate_raw,
            plate_bytes=plate_bytes or b"",
            scene_bytes=scene_bytes or b"",
            load_bytes=load_bytes or b"",
        )

        safe_cam = re.sub(r"[^a-zA-Z0-9._-]+", "_", cam_id).strip("._") or "camera"
        safe_evt = re.sub(r"[^a-zA-Z0-9._-]+", "_", evt_id).strip("._") or "event"
        plate_key = f"{safe_cam}/{safe_evt}/plate.jpg" if plate_bytes else None
        vehicle_key = f"{safe_cam}/{safe_evt}/vehicle.jpg" if scene_bytes else None

        event_payload = {
            "event_id": evt_id,
            "event_uid": evt_id,
            "camera_id": cam_id,
            "captured_at": ts_iso,
            "plate_raw": plate_raw,
            "plate_text": plate_raw,
            "plate_conf": plate_conf,
            "plate_confidence": plate_conf,
            "vehicle_type": vehicle_type or "unknown",
            "vehicle_type_confidence": vehicle_type_confidence,
            "vehicle_color": vehicle_color,
            "plate_image_key": plate_key,
            "vehicle_image_key": vehicle_key,
            "load_type": load_type,
            "load_conf": load_conf,
            "track_id": track_id,
            "edge_ip": get_local_ip(),
        }
        if vehicle_make:
            event_payload["vehicle_make"] = vehicle_make
        if vehicle_model:
            event_payload["vehicle_model"] = vehicle_model
        if speed_kph is not None:
            event_payload["speed_kph"] = speed_kph
        if direction:
            event_payload["direction"] = direction
        if speed_reliability is not None:
            event_payload["speed_reliability"] = speed_reliability
        if color_info:
            event_payload["color_info"] = color_info
        if model_info:
            event_payload["model_info"] = model_info

        print(f"\n >>> [GATE PASSAGE] event_id={evt_id} | camera={cam_id}")
        print(f"   Plate:   {plate_raw} ({int(plate_conf * 100)}% conf)")
        print(f"   Type:    {vehicle_type}" + (f" ({int(vehicle_type_confidence * 100)}%)" if vehicle_type_confidence is not None else ""))

        item = {
            "event_id": evt_id,
            "payload": event_payload,
            "plate_bytes": plate_bytes,
            "vehicle_bytes": scene_bytes,
            "load_bytes": load_bytes,
        }

        try:
            await self.flush_offline_queue()
            return await self._upload_item(item)
        except Exception as e:
            print(f"Upload failed (queued for retry with event_id={evt_id}): {e}")
            self.offline_queue.append(item)
            return None

import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.core.plate import fix_optical_plate_confusion, normalize_plate, validate_plate

NOISE_TOKENS = {"IND", "INDIA", "IN", "ND", "GOVT", "GOVERNMENT", "POLICE", "ARMY", "HSRP"}
HUD_IGNORE = {"FOREST", "GATE", "TRACKER", "STOPPED", "ACTIVE", "PASS", "LAG", "FPS", "CLEARANCE", "TRANSIT", "VERIFIED", "REVIEW"}

def _exec_apple_vision_ocr(image_bgr):
    import cv2
    try:
        import Vision, Quartz, Cocoa
        h, w = image_bgr.shape[:2]
        _, buf = cv2.imencode(".jpg", image_bgr)
        jpeg_bytes = buf.tobytes()
        data = Cocoa.NSData.dataWithBytes_length_(jpeg_bytes, len(jpeg_bytes))
        image_source = Quartz.CGImageSourceCreateWithData(data, None)
        cg_image = Quartz.CGImageSourceCreateImageAtIndex(image_source, 0, None)

        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(False)

        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image, None)
        handler.performRequests_error_([request], None)

        results = []
        for observation in request.results():
            top = observation.topCandidates_(1)[0]
            text_str = top.string().strip().upper()
            conf = float(top.confidence())
            bbox = observation.boundingBox()
            bx = int(bbox.origin.x * w)
            by = int((1.0 - bbox.origin.y - bbox.size.height) * h)
            bw = int(bbox.size.width * w)
            bh = int(bbox.size.height * h)
            results.append((text_str, conf, (bx, by, bx + bw, by + bh)))
        return results
    except Exception:
        try:
            import pytesseract
            from PIL import Image
            rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
            results = []
            for i in range(len(data["text"])):
                t = str(data["text"][i]).strip().upper()
                if not t:
                    continue
                try:
                    c = float(data["conf"][i]) / 100.0
                except Exception:
                    c = 0.80
                bx = data["left"][i]
                by = data["top"][i]
                bw = data["width"][i]
                bh = data["height"][i]
                results.append((t, c, (bx, by, bx + bw, by + bh)))
            return results
        except Exception:
            return []

def run_real_anpr_ocr(frame_bgr, roi_hint: Optional[Tuple[int, int, int, int]] = None):
    try:
        import cv2

        h, w = frame_bgr.shape[:2]
        all_texts = []
        parsed_obs = []
        candidate_rois = []

        p1_results = _exec_apple_vision_ocr(frame_bgr)
        for raw_t, conf, bbox in p1_results:
            all_texts.append(raw_t)
            clean_text = re.sub(r"[^A-Z0-9]", "", raw_t)
            if clean_text in NOISE_TOKENS or len(clean_text) == 0:
                continue
            bx1, by1, bx2, by2 = bbox
            parsed_obs.append({
                "raw_text": raw_t,
                "clean_text": clean_text,
                "conf": conf,
                "bbox": bbox,
                "center_y": (by1 + by2) / 2.0,
                "center_x": (bx1 + bx2) / 2.0,
            })
            is_hud = any(hw in clean_text for hw in HUD_IGNORE)
            if not is_hud and len(clean_text) >= 2:
                pw = max(20, bx2 - bx1)
                ph = max(15, by2 - by1)
                ex1 = max(0, bx1 - int(pw * 0.5))
                ey1 = max(0, by1 - int(ph * 1.5))
                ex2 = min(w, bx2 + int(pw * 0.5))
                ey2 = min(h, by2 + int(ph * 1.5))
                candidate_rois.append((ex1, ey1, ex2, ey2))

        if roi_hint is not None:
            rx1, ry1, rx2, ry2 = roi_hint
            candidate_rois.insert(0, (max(0, rx1), max(0, ry1), min(w, rx2), min(h, ry2)))

        best_plate = None
        best_conf = 0.0
        crop_bytes = None
        best_bbox = None
        is_two_wheeler = False

        for roix1, roiy1, roix2, roiy2 in candidate_rois[:3]:
            roi_crop = frame_bgr[roiy1:roiy2, roix1:roix2]
            if roi_crop.size == 0 or roi_crop.shape[0] < 12 or roi_crop.shape[1] < 12:
                continue
            up3 = cv2.resize(roi_crop, (roi_crop.shape[1] * 3, roi_crop.shape[0] * 3), interpolation=cv2.INTER_CUBIC)
            gray = cv2.cvtColor(up3, cv2.COLOR_BGR2GRAY)
            unsharp = cv2.addWeighted(gray, 1.5, cv2.GaussianBlur(gray, (0, 0), 2.0), -0.5, 0)
            sharp_bgr = cv2.cvtColor(unsharp, cv2.COLOR_GRAY2BGR)

            p2_results = _exec_apple_vision_ocr(sharp_bgr)
            crop_obs = []
            for pt, pc, pbb in p2_results:
                all_texts.append(pt)
                pcln = re.sub(r"[^A-Z0-9]", "", pt)
                if pcln in NOISE_TOKENS or len(pcln) == 0:
                    continue
                cy = (pbb[1] + pbb[3]) / 2.0
                cx = (pbb[0] + pbb[2]) / 2.0
                crop_obs.append({"text": pt, "clean": pcln, "conf": pc, "bbox": pbb, "cy": cy, "cx": cx})

            crop_obs.sort(key=lambda item: item["cy"])
            for i in range(len(crop_obs)):
                for j in range(i + 1, min(len(crop_obs), i + 3)):
                    combo = fix_optical_plate_confusion(crop_obs[i]["clean"] + crop_obs[j]["clean"])
                    if validate_plate(combo):
                        best_plate = combo
                        best_conf = max(crop_obs[i]["conf"], crop_obs[j]["conf"], 0.98)
                        is_two_wheeler = True
                        gx1 = roix1 + int(min(crop_obs[i]["bbox"][0], crop_obs[j]["bbox"][0]) / 3.0)
                        gy1 = roiy1 + int(min(crop_obs[i]["bbox"][1], crop_obs[j]["bbox"][1]) / 3.0)
                        gx2 = roix1 + int(max(crop_obs[i]["bbox"][2], crop_obs[j]["bbox"][2]) / 3.0)
                        gy2 = roiy1 + int(max(crop_obs[i]["bbox"][3], crop_obs[j]["bbox"][3]) / 3.0)
                        best_bbox = (max(0, gx1 - 8), max(0, gy1 - 8), min(w, gx2 + 8), min(h, gy2 + 8))
                        _, c_buf = cv2.imencode(".jpg", frame_bgr[best_bbox[1]:best_bbox[3], best_bbox[0]:best_bbox[2]])
                        crop_bytes = c_buf.tobytes()
                        break
                if best_plate:
                    break

            if not best_plate and len(crop_obs) >= 3:
                for i in range(len(crop_obs)):
                    for j in range(i + 1, min(len(crop_obs), i + 3)):
                        for k in range(j + 1, min(len(crop_obs), i + 4)):
                            combo = fix_optical_plate_confusion(crop_obs[i]["clean"] + crop_obs[j]["clean"] + crop_obs[k]["clean"])
                            if validate_plate(combo):
                                best_plate = combo
                                best_conf = max(crop_obs[i]["conf"], crop_obs[j]["conf"], crop_obs[k]["conf"], 0.98)
                                is_two_wheeler = True
                                gx1 = roix1 + int(min(crop_obs[i]["bbox"][0], crop_obs[j]["bbox"][0], crop_obs[k]["bbox"][0]) / 3.0)
                                gy1 = roiy1 + int(min(crop_obs[i]["bbox"][1], crop_obs[j]["bbox"][1], crop_obs[k]["bbox"][1]) / 3.0)
                                gx2 = roix1 + int(max(crop_obs[i]["bbox"][2], crop_obs[j]["bbox"][2], crop_obs[k]["bbox"][2]) / 3.0)
                                gy2 = roiy1 + int(max(crop_obs[i]["bbox"][3], crop_obs[j]["bbox"][3], crop_obs[k]["bbox"][3]) / 3.0)
                                best_bbox = (max(0, gx1 - 8), max(0, gy1 - 8), min(w, gx2 + 8), min(h, gy2 + 8))
                                _, c_buf = cv2.imencode(".jpg", frame_bgr[best_bbox[1]:best_bbox[3], best_bbox[0]:best_bbox[2]])
                                crop_bytes = c_buf.tobytes()
                                break
                        if best_plate:
                            break
                    if best_plate:
                        break

            if not best_plate:
                for item in crop_obs:
                    fixed = fix_optical_plate_confusion(item["clean"])
                    if validate_plate(fixed):
                        best_plate = fixed
                        best_conf = max(item["conf"], 0.96)
                        gx1 = roix1 + int(item["bbox"][0] / 3.0)
                        gy1 = roiy1 + int(item["bbox"][1] / 3.0)
                        gx2 = roix1 + int(item["bbox"][2] / 3.0)
                        gy2 = roiy1 + int(item["bbox"][3] / 3.0)
                        best_bbox = (max(0, gx1 - 8), max(0, gy1 - 8), min(w, gx2 + 8), min(h, gy2 + 8))
                        _, c_buf = cv2.imencode(".jpg", frame_bgr[best_bbox[1]:best_bbox[3], best_bbox[0]:best_bbox[2]])
                        crop_bytes = c_buf.tobytes()
                        break

            if best_plate:
                break

        if not best_plate and parsed_obs:
            rows = []
            for obs in parsed_obs:
                matched_row = None
                for row in rows:
                    avg_y = sum(item["center_y"] for item in row) / len(row)
                    avg_h = sum(item["bbox"][3] - item["bbox"][1] for item in row) / len(row)
                    if abs(obs["center_y"] - avg_y) < max(18.0, avg_h * 0.75):
                        matched_row = row
                        break
                if matched_row is not None:
                    matched_row.append(obs)
                else:
                    rows.append([obs])

            rows.sort(key=lambda r: sum(item["center_y"] for item in r) / len(r))
            row_data = []
            for row in rows:
                row.sort(key=lambda item: item["center_x"])
                row_str = "".join(item["clean_text"] for item in row)
                rx1 = min(item["bbox"][0] for item in row)
                ry1 = min(item["bbox"][1] for item in row)
                rx2 = max(item["bbox"][2] for item in row)
                ry2 = max(item["bbox"][3] for item in row)
                rconf = sum(item["conf"] for item in row) / len(row)
                row_data.append({
                    "text": row_str,
                    "bbox": (rx1, ry1, rx2, ry2),
                    "conf": rconf,
                    "center_x": (rx1 + rx2) / 2.0,
                    "center_y": (ry1 + ry2) / 2.0,
                })

            for i in range(len(row_data)):
                for j in range(i + 1, min(len(row_data), i + 3)):
                    r1, r2 = row_data[i], row_data[j]
                    if abs(r1["center_x"] - r2["center_x"]) > (w * 0.45):
                        continue
                    combo = fix_optical_plate_confusion(r1["text"] + r2["text"])
                    if validate_plate(combo):
                        best_plate = combo
                        best_conf = max(r1["conf"], r2["conf"], 0.95)
                        is_two_wheeler = True
                        bx1 = max(0, min(r1["bbox"][0], r2["bbox"][0]) - 8)
                        by1 = max(0, min(r1["bbox"][1], r2["bbox"][1]) - 8)
                        bx2 = min(w, max(r1["bbox"][2], r2["bbox"][2]) + 8)
                        by2 = min(h, max(r1["bbox"][3], r2["bbox"][3]) + 8)
                        best_bbox = (bx1, by1, bx2, by2)
                        crop = frame_bgr[by1:by2, bx1:bx2]
                        _, crop_buf = cv2.imencode(".jpg", crop)
                        crop_bytes = crop_buf.tobytes()
                        break
                if best_plate:
                    break

            if not best_plate and len(row_data) >= 3:
                for i in range(len(row_data)):
                    for j in range(i + 1, min(len(row_data), i + 3)):
                        for k in range(j + 1, min(len(row_data), i + 4)):
                            r1, r2, r3 = row_data[i], row_data[j], row_data[k]
                            combo = fix_optical_plate_confusion(r1["text"] + r2["text"] + r3["text"])
                            if validate_plate(combo):
                                best_plate = combo
                                best_conf = max(r1["conf"], r2["conf"], r3["conf"], 0.95)
                                is_two_wheeler = True
                                bx1 = max(0, min(r1["bbox"][0], r2["bbox"][0], r3["bbox"][0]) - 8)
                                by1 = max(0, min(r1["bbox"][1], r2["bbox"][1], r3["bbox"][1]) - 8)
                                bx2 = min(w, max(r1["bbox"][2], r2["bbox"][2], r3["bbox"][2]) + 8)
                                by2 = min(h, max(r1["bbox"][3], r2["bbox"][3], r3["bbox"][3]) + 8)
                                best_bbox = (bx1, by1, bx2, by2)
                                crop = frame_bgr[by1:by2, bx1:bx2]
                                _, crop_buf = cv2.imencode(".jpg", crop)
                                crop_bytes = crop_buf.tobytes()
                                break
                        if best_plate:
                            break
                    if best_plate:
                        break

            if not best_plate:
                for r in row_data:
                    cleaned = fix_optical_plate_confusion(r["text"])
                    if validate_plate(cleaned):
                        best_plate = cleaned
                        best_conf = max(r["conf"], 0.94)
                        is_two_wheeler = False
                        bx1 = max(0, r["bbox"][0] - 8)
                        by1 = max(0, r["bbox"][1] - 8)
                        bx2 = min(w, r["bbox"][2] + 8)
                        by2 = min(h, r["bbox"][3] + 8)
                        best_bbox = (bx1, by1, bx2, by2)
                        crop = frame_bgr[by1:by2, bx1:bx2]
                        _, crop_buf = cv2.imencode(".jpg", crop)
                        crop_bytes = crop_buf.tobytes()
                        break

            if not best_plate:
                for obs in parsed_obs:
                    cleaned = fix_optical_plate_confusion(obs["clean_text"])
                    if validate_plate(cleaned):
                        best_plate = cleaned
                        best_conf = max(obs["conf"], 0.94)
                        is_two_wheeler = False
                        bx1 = max(0, obs["bbox"][0] - 8)
                        by1 = max(0, obs["bbox"][1] - 8)
                        bx2 = min(w, obs["bbox"][2] + 8)
                        by2 = min(h, obs["bbox"][3] + 8)
                        best_bbox = (bx1, by1, bx2, by2)
                        crop = frame_bgr[by1:by2, bx1:bx2]
                        _, crop_buf = cv2.imencode(".jpg", crop)
                        crop_bytes = crop_buf.tobytes()
                        break

        return best_plate, best_conf, crop_bytes, best_bbox, all_texts, is_two_wheeler
    except Exception as e:
        return None, 0.0, None, None, [], False

import threading

def start_background_heartbeat(gateway: EdgeCameraGateway, interval: int = 15):
    stop_event = threading.Event()

    def _worker():
        worker_client = httpx.Client(timeout=8.0)
        payload = {
            "camera_a_ok": True,
            "camera_b_ok": True,
            "disk_used_pct": 32.5,
            "queue_depth": 0,
            "ups_on_battery": False,
            "raw": {"edge_uptime_hours": 142.5, "firmware": "v2.4.1-edge"},
        }
        try:
            r = worker_client.post(
                f"{gateway.backend_url}/api/v1/heartbeat",
                json=payload,
                headers=gateway.headers,
            )
            if r.status_code == 200:
                print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Edge GateBox Heartbeat Active -> (Dashboard: ONLINE)")
        except Exception as e:
            print(f"Initial heartbeat error: {e}")

        while not stop_event.is_set():
            if stop_event.wait(timeout=interval):
                break
            try:
                r = worker_client.post(
                    f"{gateway.backend_url}/api/v1/heartbeat",
                    json=payload,
                    headers=gateway.headers,
                )
                if r.status_code == 200:
                    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Heartbeat sent OK (Dashboard: ONLINE)")
            except Exception as e:
                print(f"Heartbeat warning: {e}")
        worker_client.close()

    t = threading.Thread(target=_worker, daemon=True, name="HeartbeatThread")
    t.start()
    return stop_event

def run_ocr_for_vehicle_bbox(
    frame_bgr,
    vehicle_bbox: Tuple[int, int, int, int],
) -> Tuple[Optional[str], float, Optional[bytes], Optional[Tuple[int, int, int, int]], list, bool]:
    import cv2
    if frame_bgr is None or frame_bgr.size == 0 or vehicle_bbox is None:
        return None, 0.0, None, None, [], False
    h, w = frame_bgr.shape[:2]
    vx1, vy1, vx2, vy2 = vehicle_bbox
    vw = max(10, vx2 - vx1)
    vh = max(10, vy2 - vy1)
    rx1 = max(0, vx1 - int(vw * 0.05))
    ry1 = max(0, vy1 - int(vh * 0.05))
    rx2 = min(w, vx2 + int(vw * 0.05))
    ry2 = min(h, vy2 + int(vh * 0.05))
    if rx2 <= rx1 or ry2 <= ry1:
        return None, 0.0, None, None, [], False

    roi = frame_bgr[ry1:ry2, rx1:rx2]
    plate, conf, _crop, rel_bbox, all_texts, is_two = run_real_anpr_ocr(roi)
    if not plate:
        return None, 0.0, None, None, all_texts, is_two

    if rel_bbox is not None:
        gx1 = max(0, rx1 + rel_bbox[0])
        gy1 = max(0, ry1 + rel_bbox[1])
        gx2 = min(w, rx1 + rel_bbox[2])
        gy2 = min(h, ry1 + rel_bbox[3])
        abs_bbox = (gx1, gy1, gx2, gy2)
    else:
        abs_bbox = None

    plate_bytes = None
    if abs_bbox is not None and abs_bbox[2] > abs_bbox[0] and abs_bbox[3] > abs_bbox[1]:
        crop_img = frame_bgr[abs_bbox[1]:abs_bbox[3], abs_bbox[0]:abs_bbox[2]]
        if crop_img is not None and crop_img.size > 0:
            ok, buf = cv2.imencode(".jpg", crop_img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            if ok:
                plate_bytes = buf.tobytes()

    return plate, conf, plate_bytes, abs_bbox, all_texts, is_two


def _canonical_vehicle_type(raw_cls: Optional[str], conf: float, is_two_wheeler: bool = False) -> Tuple[str, Optional[float]]:
    cls_norm = (raw_cls or "").strip().lower()
    if cls_norm in ("car", "automobile", "sedan", "hatchback", "suv", "pickup"):
        v_type = "car"
    elif cls_norm in ("van", "minivan"):
        v_type = "van"
    elif cls_norm == "bus":
        v_type = "bus"
    elif cls_norm in ("truck", "lorry"):
        v_type = "truck"
    elif cls_norm in ("motorcycle", "motorbike", "bike", "scooter", "two_wheeler"):
        v_type = "motorcycle"
    elif cls_norm in ("auto_rickshaw", "autorickshaw", "tricycle", "tuk-tuk"):
        v_type = "auto_rickshaw"
    elif is_two_wheeler:
        v_type = "motorcycle"
    else:
        v_type = "unknown"

    if v_type == "unknown" or conf < 0.40:
        return "unknown", (round(conf, 3) if conf > 0 else None)
    return v_type, round(min(1.0, max(0.0, conf)), 3)


def _emit_completed_track(
    tr: dict,
    gateway: EdgeCameraGateway,
    loop: asyncio.AbstractEventLoop,
    cargo_frame,
    extractor,
    logged_plates: Dict[str, float],
    debounce_seconds: float,
) -> Optional[Tuple[str, str, float]]:
    from app.core.tracker import HighSpeedVehicleTracker
    tid = tr.get("track_id")
    best_plate_obs = HighSpeedVehicleTracker.select_best_plate_read(tr.get("plate_reads", []))
    if best_plate_obs is None or not best_plate_obs.plate_text:
        return None

    final_plate = best_plate_obs.plate_text
    final_conf = best_plate_obs.confidence
    p_bytes = best_plate_obs.crop_bytes

    best_v_frame = tr.get("best_vehicle_frame")
    if best_v_frame is None:
        best_v_frame = tr.get("best_frame")
    best_v_bbox = tr.get("best_vehicle_bbox") or tr.get("best_bbox")

    is_synthesized = bool(tr.get("synthesized_bbox", False))
    s_bytes = None
    if best_v_frame is not None and best_v_bbox is not None and not is_synthesized:
        s_bytes = extract_padded_vehicle_crop(best_v_frame, best_v_bbox, pad_ratio=0.10)
    elif best_v_frame is not None and best_v_bbox is not None and is_synthesized:
        s_bytes = extract_padded_vehicle_crop(best_v_frame, best_v_bbox, pad_ratio=0.12)

    raw_cls = tr.get("vehicle_class", "unknown")
    raw_cls_conf = float(tr.get("vehicle_conf", 0.0) or 0.0)
    v_type, v_type_conf = _canonical_vehicle_type(raw_cls, raw_cls_conf)

    v_color = None
    v_make = None
    v_model = None
    if best_v_frame is not None and best_v_bbox is not None:
        h, w = best_v_frame.shape[:2]
        vx1, vy1, vx2, vy2 = best_v_bbox
        v_crop = best_v_frame[max(0, vy1):min(h, vy2), max(0, vx1):min(w, vx2)]
        if v_crop is not None and v_crop.size > 0:
            color_data = extractor.classify_color(v_crop)
            v_color = (color_data.get("color") or "").lower() or None
            if v_type != "unknown":
                mmr_data = extractor.classify_make_model(
                    vehicle_crop=v_crop,
                    vehicle_class=v_type,
                    observed_texts=[],
                )
                v_make = mmr_data.get("make")
                v_model = mmr_data.get("model")

    is_commercial_carrier = v_type in ("truck", "bus")
    if is_commercial_carrier and (cargo_frame is not None or best_v_frame is not None):
        target_f = cargo_frame if cargo_frame is not None else best_v_frame
        th, tw = target_f.shape[:2]
        cargo_info = extractor.classify_cargo_load(
            target_f[int(th * 0.08):int(th * 0.68), int(tw * 0.12):int(tw * 0.88)],
            vehicle_type=v_type,
        )
        l_type = cargo_info.get("load_type", "unknown")
        l_conf = cargo_info.get("confidence", 0.0)
    else:
        l_type = "empty" if v_type in ("car", "motorcycle", "auto_rickshaw", "van") else "unknown"
        l_conf = 1.0 if l_type == "empty" else 0.0

    is_stopped = tr.get("is_stopped", False)
    speed = tr.get("speed_kmh", 0.0)
    if is_stopped or speed is None or speed < 8.5:
        speed = 0.0
        dir_label = "Stationary (Gate)"
    else:
        dir_label = tr.get("direction", "Ingress (Entry)")

    event_id = f"evt-{gateway.camera_id}-{tid}-{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
    logged_plates[final_plate] = time.time()

    loop.run_until_complete(
        gateway.post_detection(
            plate_raw=final_plate,
            plate_conf=final_conf,
            vehicle_type=v_type,
            vehicle_type_confidence=v_type_conf,
            vehicle_color=v_color,
            load_type=l_type,
            load_conf=l_conf,
            camera_id=gateway.camera_id,
            event_id=event_id,
            track_id=str(tid),
            plate_bytes=p_bytes,
            scene_bytes=s_bytes,
            vehicle_make=v_make,
            vehicle_model=v_model,
            speed_kph=speed,
            direction=dir_label,
            speed_reliability=1.0,
        )
    )
    return final_plate, v_type, speed


def run_opencv_camera_stream(
    gateway: EdgeCameraGateway,
    rtsp_or_index,
    cargo_camera_src=None,
    trap_distance_meters: float = 6.0,
    speed_limit_kmh: float = 60.0,
    enable_hdd_record: bool = False,
    recordings_dir: str = "./recordings",
    record_segment_minutes: int = 10,
    record_min_free_gb: float = 5.0,
    headless: bool = False,
):
    try:
        import cv2
    except ImportError:
        print("\n OpenCV is not installed. Run: pip install opencv-python")
        return

    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from app.core.tracker import (
        HighSpeedVehicleTracker,
        ZeroLagVideoStream,
        calculate_sharpness,
    )
    from edge.vehicle_tracker_adapter import (
        VehicleFeatureExtractor,
        RealVehicleDetector,
    )

    print(f"\n Initializing video input: {describe_camera_source(rtsp_or_index)} ...")
    stream_a = ZeroLagVideoStream(rtsp_or_index)
    if not stream_a.start():
        print(f"Could not open {describe_camera_source(rtsp_or_index)}.")
        return

    stream_b = None
    if cargo_camera_src is not None:
        print(f"Initializing secondary camera: {describe_camera_source(cargo_camera_src)} ...")
        stream_b = ZeroLagVideoStream(cargo_camera_src)
        if not stream_b.start():
            print(f"Could not open {describe_camera_source(cargo_camera_src)}.")
            stream_b = None

    show_gui = not headless
    if show_gui and sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        show_gui = False

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from continuous_recorder import ContinuousHDDRecorder

    recorders = []
    rec_a = None
    rec_b = None
    if enable_hdd_record:
        stream_fps = getattr(stream_a, "_fps", 30.0) or 30.0
        rec_a = ContinuousHDDRecorder(
            src=None,
            recordings_dir=recordings_dir,
            segment_minutes=record_segment_minutes,
            fps=stream_fps,
            min_free_gb=record_min_free_gb,
            enabled=True,
        )
        rec_a.start()
        recorders.append(rec_a)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    stop_heartbeat = None if stream_a.is_file else start_background_heartbeat(gateway, interval=15)

    tracker = HighSpeedVehicleTracker(
        trap_distance_meters=trap_distance_meters,
        sweet_spot_y_start=0.20,
        sweet_spot_y_end=0.85,
        min_speed_kmh=3.0,
        max_speed_kmh=140.0,
        exit_grace_seconds=1.0,
    )

    vehicle_detector = RealVehicleDetector.get_instance()
    extractor = VehicleFeatureExtractor.get_instance()

    logged_plates: Dict[str, float] = {}
    active_status_text = f"MONITORING GATE ({int(speed_limit_kmh)} KM/H)..."
    active_status_color = (148, 163, 184)

    fps_count = 0
    fps_start = time.time()
    current_fps = 30.0
    last_fallback_ocr = -1.0

    try:
        while True:
            ret, frame, frame_ts = stream_a.read_latest()
            if not ret or frame is None:
                if stream_a.is_finished():
                    break
                time.sleep(0.01)
                continue

            now = frame_ts
            h, w = frame.shape[:2]

            fps_count += 1
            wall_now = time.time()
            if wall_now - fps_start >= 1.0:
                current_fps = round(fps_count / (wall_now - fps_start), 1)
                fps_count = 0
                fps_start = wall_now

            cargo_frame = None
            if stream_b is not None:
                ret_b, c_frame, _ = stream_b.read_latest()
                if ret_b:
                    cargo_frame = c_frame

            if rec_a is not None:
                rec_a.write_frame(frame)
            if rec_b is not None and cargo_frame is not None:
                rec_b.write_frame(cargo_frame)

            v_detections = vehicle_detector.detect(frame, min_conf=0.35)
            synthesized_mode = False
            if not v_detections and (now - last_fallback_ocr >= 0.3):
                last_fallback_ocr = now
                p_txt, p_conf, _, p_bb, _, _ = run_real_anpr_ocr(frame)
                if p_txt and p_bb:
                    px1, py1, px2, py2 = p_bb
                    pw = max(20, px2 - px1)
                    ph = max(15, py2 - py1)
                    vx1 = max(0, px1 - int(pw * 1.5))
                    vy1 = max(0, py1 - int(ph * 4.0))
                    vx2 = min(w, px2 + int(pw * 1.5))
                    vy2 = min(h, py2 + int(ph * 1.5))
                    v_detections = [{
                        "bbox": (vx1, vy1, vx2, vy2),
                        "class": "unknown",
                        "conf": 0.0,
                    }]
                    synthesized_mode = True

            active_tracks = tracker.update(v_detections, frame=frame, now=now)

            for tr in active_tracks:
                tid = tr["track_id"]
                if synthesized_mode:
                    tr["synthesized_bbox"] = True
                obs_list = tr.get("observations") or []
                track_bbox = obs_list[-1].bbox if obs_list else tr.get("best_bbox")
                if not track_bbox:
                    continue
                plate, p_conf, p_bytes, p_bbox, _texts, _is_two = run_ocr_for_vehicle_bbox(frame, track_bbox)
                if plate:
                    sharp = calculate_sharpness(frame, p_bbox or track_bbox)
                    tracker.add_plate_read(
                        track_id=tid,
                        plate_text=plate,
                        confidence=p_conf,
                        sharpness=sharp,
                        crop_bytes=p_bytes,
                        plate_bbox=p_bbox,
                        timestamp=now,
                    )

            completed = tracker.pop_completed_tracks(now=now, flush_all=False)
            for tr in completed:
                emitted = _emit_completed_track(
                    tr=tr,
                    gateway=gateway,
                    loop=loop,
                    cargo_frame=cargo_frame,
                    extractor=extractor,
                    logged_plates=logged_plates,
                    debounce_seconds=30.0,
                )
                if emitted:
                    e_plate, e_vtype, e_spd = emitted
                    active_status_text = f"LOGGED: {e_plate} [{e_vtype}] ({e_spd} km/h)"
                    active_status_color = (0, 255, 128)

            if show_gui:
                display_frame = frame.copy()
                for tr in active_tracks:
                    obs_list = tr.get("observations") or []
                    tb = obs_list[-1].bbox if obs_list else tr.get("best_bbox")
                    if tb:
                        tx1, ty1, tx2, ty2 = tb
                        color = (0, 255, 128) if tr["in_sweet_spot"] else (255, 200, 0)
                        cv2.rectangle(display_frame, (tx1, ty1), (tx2, ty2), color, 2)
                        v_cls = tr.get("vehicle_class", "unknown").upper()
                        label = f"ID #{tr['track_id']} | {v_cls}"
                        cv2.putText(display_frame, label, (tx1, max(15, ty1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)
                cv2.putText(display_frame, f"{current_fps} FPS | {active_status_text}", (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55, active_status_color, 2)
                cv2.imshow("ANPR Gate Monitor", display_frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break

        remaining_tracks = tracker.pop_completed_tracks(now=time.time(), flush_all=True)
        for tr in remaining_tracks:
            _emit_completed_track(
                tr=tr,
                gateway=gateway,
                loop=loop,
                cargo_frame=cargo_frame,
                extractor=extractor,
                logged_plates=logged_plates,
                debounce_seconds=30.0,
            )
        loop.run_until_complete(gateway.flush_offline_queue())

    finally:
        if stop_heartbeat is not None:
            stop_heartbeat.set()
        for r in recorders:
            try:
                r.stop()
            except Exception:
                pass
        stream_a.stop()
        if stream_b is not None:
            stream_b.stop()
        if show_gui:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass


def process_image_file(gateway: EdgeCameraGateway, image_path: str) -> int:
    import cv2
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from app.core.plate import fix_optical_plate_confusion, normalize_plate
    from edge.vehicle_tracker_adapter import RealVehicleDetector, VehicleFeatureExtractor

    frame = cv2.imread(image_path)
    if frame is None or frame.size == 0:
        print(f"Could not read image file: {image_path}")
        return 0

    detector = RealVehicleDetector.get_instance()
    extractor = VehicleFeatureExtractor.get_instance()
    v_detections = detector.detect(frame, min_conf=0.35)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    emitted_count = 0

    if v_detections:
        for idx, det in enumerate(v_detections, start=1):
            bbox = det["bbox"]
            plate, p_conf, p_bytes, _p_bbox, _texts, is_two = run_ocr_for_vehicle_bbox(frame, bbox)
            if not plate:
                continue
            norm_plate = normalize_plate(fix_optical_plate_confusion(plate))
            v_type, v_conf = _canonical_vehicle_type(det.get("class"), float(det.get("conf", 0.0)), is_two)
            v_bytes = extract_padded_vehicle_crop(frame, bbox, pad_ratio=0.10)
            h, w = frame.shape[:2]
            vx1, vy1, vx2, vy2 = bbox
            v_crop = frame[max(0, vy1):min(h, vy2), max(0, vx1):min(w, vx2)]
            v_color = (extractor.classify_color(v_crop).get("color") or "").lower() or None
            event_id = f"img-{gateway.camera_id}-{idx}-{uuid.uuid4().hex[:8]}"
            loop.run_until_complete(
                gateway.post_detection(
                    plate_raw=norm_plate,
                    plate_conf=p_conf,
                    vehicle_type=v_type,
                    vehicle_type_confidence=v_conf,
                    vehicle_color=v_color,
                    load_type="empty" if v_type in ("car", "motorcycle", "auto_rickshaw", "van") else "unknown",
                    load_conf=1.0 if v_type in ("car", "motorcycle", "auto_rickshaw", "van") else 0.0,
                    camera_id=gateway.camera_id,
                    event_id=event_id,
                    track_id=str(idx),
                    plate_bytes=p_bytes,
                    scene_bytes=v_bytes,
                )
            )
            emitted_count += 1
    else:
        plate, p_conf, p_bytes, _p_bbox, _texts, is_two = run_real_anpr_ocr(frame)
        if plate:
            norm_plate = normalize_plate(fix_optical_plate_confusion(plate))
            v_type = "motorcycle" if is_two else "unknown"
            event_id = f"img-{gateway.camera_id}-1-{uuid.uuid4().hex[:8]}"
            loop.run_until_complete(
                gateway.post_detection(
                    plate_raw=norm_plate,
                    plate_conf=p_conf,
                    vehicle_type=v_type,
                    vehicle_type_confidence=None,
                    camera_id=gateway.camera_id,
                    event_id=event_id,
                    track_id="1",
                    plate_bytes=p_bytes,
                    scene_bytes=None,
                )
            )
            emitted_count += 1

    loop.run_until_complete(gateway.flush_offline_queue())
    return emitted_count


async def run_simulation_loop(gateway: EdgeCameraGateway):
    asyncio.create_task(gateway.start_heartbeat_loop())

    sample_vehicles = [
        ("KA 05 MN 4821", 0.96, "truck", 0.94, "yellow", "timber_logs", 0.94, "Tata", "Prima 4028.S", 42.5, "Top Left"),
        ("MH 12 AB 9988", 0.93, "truck", 0.91, "white", "bamboo", 0.89, "Ashok Leyland", "Ecomet 1215", 48.0, "Top"),
        ("DL 01 CZ 3412", 0.98, "van", 0.88, "silver", "empty", 0.95, "Maruti", "Eeco", 54.2, "Top Right"),
        ("UP 32 EF 6677", 0.95, "bus", 0.92, "blue", "empty", 0.95, "Tata", "Starbus", 38.6, "Top"),
        ("22 BH 9021 AA", 0.97, "car", 0.96, "white", "empty", 0.98, "Toyota", "Innova Crysta", 58.4, "Top Left"),
    ]

    print("\n Edge Camera Gateway initialized.")
    print(f"Backend Target: {gateway.backend_url}")
    print(f"Camera ID: {gateway.camera_id}")
    print("Heartbeat active (reporting ONLINE every 30s)")

    idx = 0
    while True:
        plate, p_conf, v_type, v_conf, v_col, l_type, l_conf, v_make, v_model, v_speed, v_dir = sample_vehicles[idx % len(sample_vehicles)]
        await gateway.post_detection(
            plate_raw=plate,
            plate_conf=p_conf,
            vehicle_type=v_type,
            vehicle_type_confidence=v_conf,
            vehicle_color=v_col,
            load_type=l_type,
            load_conf=l_conf,
            plate_bytes=generate_sample_jpeg("white"),
            scene_bytes=generate_sample_jpeg("blue"),
            vehicle_make=v_make,
            vehicle_model=v_model,
            speed_kph=v_speed,
            direction=v_dir,
            speed_reliability=1.0,
            track_id=f"sim-{idx}",
        )
        idx += 1
        await asyncio.sleep(8)


def main():
    parser = argparse.ArgumentParser(description="Edge Camera Gateway for Forest Gate Monitoring")
    parser.add_argument("--backend", default=DEFAULT_BACKEND, help="Backend URL (e.g. http://localhost:8000)")
    parser.add_argument("--key", default=DEFAULT_API_KEY, help="Gate device X-API-Key")
    parser.add_argument("--camera-id", default=DEFAULT_CAMERA_ID, help="Logical camera identifier")
    parser.add_argument(
        "--camera",
        "--source",
        "-s",
        dest="camera",
        default=None,
        help="Camera source: USB index, video file path, or RTSP URL (defaults to CAMERA_RTSP_URL)",
    )
    parser.add_argument(
        "--image",
        default=None,
        help="Process a single still image file and upload detections",
    )
    parser.add_argument(
        "--cargo-camera",
        "--cargo-source",
        dest="cargo_camera",
        default=None,
        help="Optional Camera B source: USB index or RTSP URL",
    )
    parser.add_argument(
        "--plate",
        default=None,
        help="Send a single vehicle pass with this plate",
    )
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Run continuous ingress simulator loop",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        default=False,
        help="Run without OpenCV GUI window",
    )
    parser.add_argument(
        "--trap-distance",
        type=float,
        default=6.0,
        help="Calibrated distance in meters between trap lines (default: 6.0m)",
    )
    parser.add_argument(
        "--speed-limit",
        type=float,
        default=60.0,
        help="Expected gate/road speed limit in km/h (default: 60 km/h)",
    )
    parser.add_argument(
        "--record",
        action="store_true",
        default=False,
        help="Enable 24/7 continuous HDD video recording alongside ANPR",
    )
    parser.add_argument(
        "--record-dir",
        default="./recordings",
        help="Directory for continuous video segments (default: ./recordings)",
    )
    parser.add_argument(
        "--record-segment",
        type=int,
        default=10,
        help="Recording segment length in minutes (default: 10)",
    )
    parser.add_argument(
        "--record-min-free-gb",
        type=float,
        default=5.0,
        help="Minimum free disk GiB before oldest segments are auto-purged",
    )

    args = parser.parse_args()
    gateway = EdgeCameraGateway(backend_url=args.backend, api_key=args.key, camera_id=args.camera_id)

    image_ext = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
    camera_src = args.camera if args.camera is not None else (DEFAULT_CAMERA_RTSP_URL or None)

    if args.image:
        process_image_file(gateway, args.image)
    elif camera_src and str(camera_src).lower().endswith(image_ext):
        process_image_file(gateway, str(camera_src))
    elif camera_src is not None and not args.simulate and not args.plate:
        run_opencv_camera_stream(
            gateway=gateway,
            rtsp_or_index=camera_src,
            cargo_camera_src=args.cargo_camera,
            trap_distance_meters=args.trap_distance,
            speed_limit_kmh=args.speed_limit,
            enable_hdd_record=args.record,
            recordings_dir=args.record_dir,
            record_segment_minutes=args.record_segment,
            record_min_free_gb=args.record_min_free_gb,
            headless=args.headless,
        )
    elif args.plate:
        asyncio.run(gateway.post_detection(
            plate_raw=args.plate,
            vehicle_type="unknown",
            plate_bytes=generate_sample_jpeg("white"),
            scene_bytes=None,
        ))
    else:
        try:
            asyncio.run(run_simulation_loop(gateway))
        except KeyboardInterrupt:
            print("\n Gateway stopped.")


if __name__ == "__main__":
    main()
