from collections import Counter, deque
import dataclasses
import math
import os
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.core.plate import fix_optical_plate_confusion, normalize_plate, validate_plate


def calculate_sharpness(image_bgr: np.ndarray, bbox: Optional[Tuple[int, int, int, int]] = None) -> float:
    if image_bgr is None or image_bgr.size == 0:
        return 0.0

    if bbox:
        x1, y1, x2, y2 = bbox
        h, w = image_bgr.shape[:2]
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(x1 + 1, min(x2, w))
        y2 = max(y1 + 1, min(y2, h))
        roi = image_bgr[y1:y2, x1:x2]
    else:
        roi = image_bgr

    if roi.size == 0:
        return 0.0

    try:
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        variance = float(laplacian.var())
        return round(variance, 2)
    except Exception:
        return 0.0


def compute_vehicle_visibility_score(
    bbox: Tuple[int, int, int, int],
    frame_shape: Tuple[int, ...],
    sharpness: float,
) -> float:
    h, w = frame_shape[:2]
    x1, y1, x2, y2 = bbox
    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)
    area_ratio = min(1.0, (bw * bh) / float(max(1, w * h)))

    edge_pad_x = max(4, int(w * 0.015))
    edge_pad_y = max(4, int(h * 0.015))
    clipped_edges = 0
    if x1 <= edge_pad_x:
        clipped_edges += 1
    if y1 <= edge_pad_y:
        clipped_edges += 1
    if x2 >= w - edge_pad_x:
        clipped_edges += 1
    if y2 >= h - edge_pad_y:
        clipped_edges += 1

    visibility_factor = max(0.25, 1.0 - (0.22 * clipped_edges))
    return round((sharpness + 10.0) * (0.3 + area_ratio * 2.0) * visibility_factor, 3)


@dataclasses.dataclass
class TrackObservation:
    timestamp: float
    center_y: float
    center_x: float
    bbox: Tuple[int, int, int, int]
    sharpness: float
    frame: Optional[np.ndarray] = None


@dataclasses.dataclass
class PlateReadObservation:
    plate_text: str
    confidence: float
    sharpness: float
    crop_bytes: Optional[bytes]
    plate_bbox: Optional[Tuple[int, int, int, int]]
    timestamp: float


class HighSpeedVehicleTracker:

    def __init__(
        self,
        trap_distance_meters: float = 6.0,
        sweet_spot_y_start: float = 0.25,
        sweet_spot_y_end: float = 0.80,
        min_speed_kmh: float = 5.0,
        max_speed_kmh: float = 140.0,
        exit_grace_seconds: float = 1.0,
    ):
        self.trap_distance_meters = trap_distance_meters
        self.sweet_spot_y_start = sweet_spot_y_start
        self.sweet_spot_y_end = sweet_spot_y_end
        self.min_speed_kmh = min_speed_kmh
        self.max_speed_kmh = max_speed_kmh
        self.exit_grace_seconds = exit_grace_seconds

        self._tracks: Dict[int, dict] = {}
        self._next_track_id: int = 1
        self._lock = threading.Lock()
        self._logged_tracks = set()

    def update(
        self,
        detections: List[Tuple[int, int, int, int]],
        frame: Optional[np.ndarray] = None,
        now: Optional[float] = None,
    ) -> List[dict]:
        if now is None:
            now = time.time()

        frame_h = frame.shape[0] if frame is not None else 720
        frame_w = frame.shape[1] if frame is not None else 1280

        with self._lock:
            assigned_track_ids = set()
            active_events = []

            for item in detections:
                if isinstance(item, dict):
                    bbox = item.get("bbox", (0, 0, 0, 0))
                    v_class = item.get("class", "unknown")
                    v_conf = item.get("conf", 0.0)
                else:
                    bbox = item
                    v_class = "unknown"
                    v_conf = 0.0

                x1, y1, x2, y2 = bbox
                cx = (x1 + x2) / 2.0
                cy = (y1 + y2) / 2.0
                norm_cy = cy / frame_h

                sharpness = calculate_sharpness(frame, bbox) if frame is not None else 100.0
                vis_score = compute_vehicle_visibility_score(bbox, (frame_h, frame_w), sharpness) if frame is not None else sharpness

                best_tid = None
                best_dist = float("inf")

                for tid, tr in self._tracks.items():
                    if tid in assigned_track_ids:
                        continue

                    last_obs = tr["observations"][-1]
                    dt_last = max(0.001, now - tr["last_seen"])

                    if dt_last > 0.6 and norm_cy <= self.sweet_spot_y_start + 0.15:
                        continue

                    if last_obs.center_y > (self.sweet_spot_y_end * frame_h) and cy < (self.sweet_spot_y_start * frame_h + 50):
                        continue

                    dist = math.hypot(cx - last_obs.center_x, cy - last_obs.center_y)
                    max_allowed_dist = min(550.0, max(220.0, 1600.0 * dt_last))
                    if dist < max_allowed_dist and dist < best_dist:
                        best_dist = dist
                        best_tid = tid

                if best_tid is None:
                    best_tid = self._next_track_id
                    self._next_track_id += 1
                    self._tracks[best_tid] = {
                        "track_id": best_tid,
                        "created_at": now,
                        "last_seen": now,
                        "observations": [],
                        "plate_reads": [],
                        "class_votes": [],
                        "in_sweet_spot": False,
                        "sweet_spot_enter_time": None,
                        "sweet_spot_exit_time": None,
                        "speed_kmh": 0.0,
                        "best_frame": None,
                        "best_sharpness": 0.0,
                        "best_bbox": bbox,
                        "best_vehicle_frame": None,
                        "best_vehicle_bbox": bbox,
                        "best_vehicle_score": -1.0,
                        "vehicle_class": v_class,
                        "vehicle_conf": v_conf,
                        "triggered": False,
                        "exited": False,
                        "is_stopped": True,
                        "motion_state": "CALCULATING",
                        "direction": "Stationary (Gate)",
                    }

                assigned_track_ids.add(best_tid)
                tr = self._tracks[best_tid]
                tr["last_seen"] = now
                if v_class and v_class != "unknown":
                    tr["class_votes"].append((v_class, float(v_conf)))
                    best_cls, best_cls_conf = self._resolve_vehicle_class(tr["class_votes"])
                    tr["vehicle_class"] = best_cls
                    tr["vehicle_conf"] = best_cls_conf
                elif tr["vehicle_class"] == "unknown" and v_conf:
                    tr["vehicle_conf"] = max(tr.get("vehicle_conf", 0.0), float(v_conf))

                obs = TrackObservation(
                    timestamp=now,
                    center_y=cy,
                    center_x=cx,
                    bbox=bbox,
                    sharpness=sharpness,
                    frame=frame.copy() if frame is not None else None,
                )
                tr["observations"].append(obs)

                if frame is not None and vis_score >= tr["best_vehicle_score"]:
                    tr["best_vehicle_score"] = vis_score
                    tr["best_vehicle_frame"] = frame.copy()
                    tr["best_vehicle_bbox"] = bbox

                first_obs = tr["observations"][0]
                dt_track = max(0.001, now - first_obs.timestamp)
                dy_track = cy - first_obs.center_y
                dx_track = cx - first_obs.center_x
                dist_track = math.hypot(dx_track, dy_track)

                trap_px = max(80.0, (self.sweet_spot_y_end - self.sweet_spot_y_start) * frame_h)
                speed_mps = (dist_track / trap_px) * self.trap_distance_meters / dt_track
                computed_kph = round(speed_mps * 3.6, 1)

                px_per_sec = dist_track / dt_track

                if dy_track > 25:
                    dir_label = "Ingress (Entry)"
                elif dy_track < -25:
                    dir_label = "Egress (Exit)"
                elif abs(dx_track) > 25:
                    dir_label = "Lateral Crossing"
                else:
                    dir_label = "Stationary (Gate)"

                if dist_track < 60.0 or computed_kph < 8.5 or px_per_sec < 50.0:
                    tr["is_stopped"] = True
                    tr["speed_kmh"] = 0.0
                    tr["motion_state"] = "STOPPED"
                    tr["direction"] = "Stationary (Gate)"
                else:
                    tr["is_stopped"] = False
                    tr["motion_state"] = "MOVING"
                    tr["speed_kmh"] = round(min(self.max_speed_kmh, computed_kph), 1)
                    tr["direction"] = dir_label

                if tr["best_frame"] is None and frame is not None:
                    tr["best_frame"] = frame.copy()
                    tr["best_sharpness"] = sharpness
                    tr["best_bbox"] = bbox

                in_sweet_spot = self.sweet_spot_y_start <= norm_cy <= self.sweet_spot_y_end
                if in_sweet_spot:
                    if not tr["in_sweet_spot"]:
                        tr["in_sweet_spot"] = True
                        tr["sweet_spot_enter_time"] = now

                    if tr["best_frame"] is None or sharpness >= tr["best_sharpness"]:
                        tr["best_sharpness"] = sharpness
                        tr["best_bbox"] = bbox
                        if frame is not None:
                            tr["best_frame"] = frame.copy()

                elif tr["in_sweet_spot"] and norm_cy > self.sweet_spot_y_end:
                    tr["exited"] = True
                    if tr["sweet_spot_exit_time"] is None:
                        tr["sweet_spot_exit_time"] = now
                        if tr["sweet_spot_enter_time"]:
                            dt = tr["sweet_spot_exit_time"] - tr["sweet_spot_enter_time"]
                            if dt > 0.05:
                                speed = (self.trap_distance_meters / dt) * 3.6
                                if self.min_speed_kmh <= speed <= self.max_speed_kmh:
                                    tr["speed_kmh"] = round(speed, 1)
                                    tr["is_stopped"] = False
                                    tr["motion_state"] = "MOVING"

                active_events.append(tr)

            return active_events

    @staticmethod
    def _resolve_vehicle_class(votes: List[Tuple[str, float]]) -> Tuple[str, float]:
        if not votes:
            return "unknown", 0.0
        scores: Dict[str, float] = {}
        counts: Counter = Counter()
        for cls_name, conf in votes:
            if not cls_name or cls_name == "unknown":
                continue
            scores[cls_name] = scores.get(cls_name, 0.0) + max(0.1, conf)
            counts[cls_name] += 1
        if not scores:
            return "unknown", 0.0
        best_cls = max(scores.keys(), key=lambda c: scores[c])
        avg_conf = round(scores[best_cls] / max(1, counts[best_cls]), 3)
        return best_cls, min(1.0, avg_conf)

    def add_plate_read(
        self,
        track_id: int,
        plate_text: str,
        confidence: float,
        sharpness: float,
        crop_bytes: Optional[bytes],
        plate_bbox: Optional[Tuple[int, int, int, int]],
        timestamp: float,
    ) -> None:
        if not plate_text:
            return
        with self._lock:
            tr = self._tracks.get(track_id)
            if not tr:
                return
            tr["plate_reads"].append(
                PlateReadObservation(
                    plate_text=plate_text,
                    confidence=confidence,
                    sharpness=sharpness,
                    crop_bytes=crop_bytes,
                    plate_bbox=plate_bbox,
                    timestamp=timestamp,
                )
            )

    @staticmethod
    def select_best_plate_read(plate_reads: List[PlateReadObservation]) -> Optional[PlateReadObservation]:
        if not plate_reads:
            return None
        votes: Dict[str, float] = {}
        grouped: Dict[str, List[PlateReadObservation]] = {}
        for pr in plate_reads:
            norm = normalize_plate(fix_optical_plate_confusion(pr.plate_text))
            if not norm:
                continue
            valid_bonus = 0.5 if validate_plate(norm) else 0.0
            votes[norm] = votes.get(norm, 0.0) + pr.confidence + valid_bonus
            grouped.setdefault(norm, []).append(pr)

        if not votes:
            return None

        winning_plate = max(votes.keys(), key=lambda p: votes[p])
        winning_obs = grouped[winning_plate]
        best_obs = max(winning_obs, key=lambda o: (o.sharpness, o.confidence))
        return PlateReadObservation(
            plate_text=winning_plate,
            confidence=max(o.confidence for o in winning_obs),
            sharpness=best_obs.sharpness,
            crop_bytes=best_obs.crop_bytes,
            plate_bbox=best_obs.plate_bbox,
            timestamp=best_obs.timestamp,
        )

    def pop_completed_tracks(self, now: float, flush_all: bool = False) -> List[dict]:
        completed = []
        with self._lock:
            to_remove = []
            for tid, tr in self._tracks.items():
                idle = now - tr["last_seen"]
                ready_to_emit = flush_all or tr.get("exited", False) or idle >= self.exit_grace_seconds
                if ready_to_emit and not tr.get("triggered"):
                    tr["triggered"] = True
                    completed.append(tr)
                if flush_all or idle >= self.exit_grace_seconds:
                    to_remove.append(tid)
            for tid in to_remove:
                del self._tracks[tid]
                self._logged_tracks.discard(tid)
        return completed


class ZeroLagVideoStream:

    def __init__(
        self,
        src,
        buffer_size: int = 60,
        status_logger: Optional[Callable[[str], None]] = None,
    ):
        self.src = src
        self.buffer_size = buffer_size
        self._status_logger = status_logger or print
        self._cap = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self._latest_frame: Optional[np.ndarray] = None
        self._latest_time: float = 0.0
        self._frame_history: deque = deque(maxlen=buffer_size)
        self._fps: float = 30.0
        self._eof: bool = False

        src_str = str(src).strip()
        self.is_rtsp = src_str.lower().startswith("rtsp://")
        self.is_camera_index = src_str.isdigit()
        self.is_file = (not self.is_rtsp) and (not self.is_camera_index)

    def _safe_source_label(self) -> str:
        if self.is_rtsp:
            return "RTSP camera stream"
        if self.is_camera_index:
            return f"local camera #{self.src}"
        return f"video file '{os.path.basename(str(self.src))}'"

    def _open_capture(self) -> bool:
        src_val = int(self.src) if self.is_camera_index else str(self.src)
        if self.is_rtsp:
            os.environ.setdefault(
                "OPENCV_FFMPEG_CAPTURE_OPTIONS",
                "rtsp_transport;tcp|stimeout;5000000",
            )
            cap = cv2.VideoCapture(src_val, cv2.CAP_FFMPEG)
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(src_val)
        elif isinstance(src_val, int):
            cap = cv2.VideoCapture(src_val, cv2.CAP_AVFOUNDATION)
            try:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            except Exception:
                pass
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(src_val)
        else:
            cap = cv2.VideoCapture(src_val)

        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass

        if not cap or not cap.isOpened():
            if cap:
                cap.release()
            return False

        self._cap = cap
        cam_fps = self._cap.get(cv2.CAP_PROP_FPS)
        if cam_fps and 5.0 < cam_fps <= 120.0:
            self._fps = cam_fps
        return True

    def start(self) -> bool:
        if self.is_rtsp:
            self._status_logger("Connecting to RTSP camera stream (TCP preferred)...")
            backoff = 1.0
            for attempt in range(4):
                if self._open_capture():
                    self._status_logger("RTSP stream connected.")
                    break
                if attempt == 3:
                    self._status_logger("Initial RTSP connection failed; continuing with background reconnect.")
                else:
                    self._status_logger(f"RTSP connection unavailable; retrying in {backoff:.1f}s...")
                    time.sleep(backoff)
                    backoff = min(30.0, backoff * 2.0)
        else:
            if not self._open_capture():
                self._status_logger(f"Could not open {self._safe_source_label()}.")
                return False
            self._status_logger(f"Opened {self._safe_source_label()}.")

        if self.is_camera_index and self._cap is not None:
            for _ in range(15):
                ret, frame = self._cap.read()
                time.sleep(0.03)
                if ret and frame is not None and frame.mean() > 10.0:
                    with self._lock:
                        self._latest_frame = frame
                        self._latest_time = time.time()
                    break

        if self.is_file:
            return True

        self._running = True
        self._thread = threading.Thread(target=self._capture_worker, daemon=True, name="ZeroLagGrabber")
        self._thread.start()
        return True

    def _capture_worker(self):
        backoff = 1.0
        consecutive_failures = 0

        while self._running:
            if not self._cap or not self._cap.isOpened():
                if self.is_rtsp:
                    self._status_logger(f"RTSP stream offline; reconnecting in {backoff:.1f}s...")
                    time.sleep(backoff)
                    if self._open_capture():
                        self._status_logger("RTSP stream reconnected.")
                        backoff = 1.0
                        consecutive_failures = 0
                    else:
                        backoff = min(30.0, backoff * 2.0)
                    continue
                time.sleep(0.1)
                continue

            ret, frame = self._cap.read()
            now = time.time()
            if not ret or frame is None:
                consecutive_failures += 1
                if self.is_rtsp and consecutive_failures >= 15:
                    self._status_logger("RTSP stream dropped; resetting capture session...")
                    try:
                        self._cap.release()
                    except Exception:
                        pass
                    self._cap = None
                    consecutive_failures = 0
                    continue
                time.sleep(0.02)
                continue

            consecutive_failures = 0
            backoff = 1.0
            with self._lock:
                self._latest_frame = frame
                self._latest_time = now
                self._frame_history.append((now, frame))

    def read_latest(self) -> Tuple[bool, Optional[np.ndarray], float]:
        if self.is_file:
            if not self._cap or not self._cap.isOpened():
                self._eof = True
                return False, None, 0.0
            ret, frame = self._cap.read()
            if not ret or frame is None:
                self._eof = True
                return False, None, 0.0
            pos_msec = self._cap.get(cv2.CAP_PROP_POS_MSEC)
            ts = (pos_msec / 1000.0) if pos_msec and pos_msec > 0 else (self._latest_time + (1.0 / max(1.0, self._fps)))
            self._latest_time = ts
            return True, frame, ts

        with self._lock:
            if self._latest_frame is None:
                return False, None, 0.0
            return True, self._latest_frame.copy(), self._latest_time

    def is_finished(self) -> bool:
        return self.is_file and self._eof

    def get_recent_burst(self, duration_seconds: float = 0.5) -> List[Tuple[float, np.ndarray]]:
        now = time.time()
        cutoff = now - duration_seconds
        with self._lock:
            return [(t, f.copy()) for (t, f) in self._frame_history if t >= cutoff]

    def stop(self):
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
