from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
MODULE_DATA_DIR = BASE_DIR / "modules" / "vehicle_detection_tracker" / "VehicleDetectionTracker" / "data"

COLOR_WEIGHTS = MODULE_DATA_DIR / "model-weights-spectrico-car-colors-mobilenet-224x224-052EAC82.pb"
COLOR_LABELS = MODULE_DATA_DIR / "color_labels.txt"
MMR_WEIGHTS = MODULE_DATA_DIR / "model-weights-spectrico-mmr-mobilenet-128x128-344FF72B.pb"
MMR_LABELS = MODULE_DATA_DIR / "model_labels.txt"

def resize_and_pad(img: np.ndarray, size: Tuple[int, int], pad_color: int = 0) -> np.ndarray:
    h, w = img.shape[:2]
    sh, sw = size

    if h == 0 or w == 0:
        return np.zeros((sh, sw, 3), dtype=np.uint8)

    interp = cv2.INTER_AREA if (h > sh or w > sw) else cv2.INTER_CUBIC
    aspect = w / h

    if aspect > 1:
        new_w = sw
        new_h = int(np.round(new_w / aspect))
        pad_vert = (sh - new_h) / 2
        pad_top, pad_bot = int(np.floor(pad_vert)), int(np.ceil(pad_vert))
        pad_left, pad_right = 0, 0
    elif aspect < 1:
        new_h = sh
        new_w = int(np.round(new_h * aspect))
        pad_horz = (sw - new_w) / 2
        pad_left, pad_right = int(np.floor(pad_horz)), int(np.ceil(pad_horz))
        pad_top, pad_bot = 0, 0
    else:
        new_h, new_w = sh, sw
        pad_left, pad_right, pad_top, pad_bot = 0, 0, 0, 0

    scaled = cv2.resize(img, (new_w, new_h), interpolation=interp)
    return cv2.copyMakeBorder(
        scaled,
        pad_top,
        pad_bot,
        pad_left,
        pad_right,
        borderType=cv2.BORDER_CONSTANT,
        value=[pad_color, pad_color, pad_color] if len(img.shape) == 3 else pad_color,
    )

class SpectricoClassifierDNN:

    def __init__(
        self,
        weights_path: Path,
        labels_path: Path,
        input_size: Tuple[int, int],
        encoding: str = "utf-8",
    ):
        self.input_size = input_size
        self.labels: List[str] = []
        self.net: Optional[cv2.dnn.Net] = None
        self.loaded = False

        try:
            if weights_path.exists() and labels_path.exists():
                with open(labels_path, "r", encoding=encoding, errors="replace") as f:
                    self.labels = [line.strip() for line in f if line.strip()]

                self.net = cv2.dnn.readNetFromTensorflow(str(weights_path))
                self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                self.loaded = True
        except Exception as e:
            self.loaded = False
            self.error = str(e)

    def predict(self, img: np.ndarray, top_k: int = 3) -> List[Dict[str, Any]]:
        if not self.loaded or self.net is None or img is None or img.size == 0:
            return []

        try:
            padded = resize_and_pad(img, self.input_size)
            blob = cv2.dnn.blobFromImage(
                padded,
                scalefactor=1.0 / 127.5,
                size=self.input_size,
                mean=(127.5, 127.5, 127.5),
                swapRB=True,
                crop=False,
            )
            self.net.setInput(blob)
            preds = self.net.forward("softmax/Softmax")[0]

            top_indices = np.argsort(preds)[-top_k:][::-1]
            results = []
            for idx in top_indices:
                label = self.labels[idx] if idx < len(self.labels) else f"class_{idx}"
                results.append({"label": label, "prob": float(preds[idx])})
            return results
        except Exception:
            return []

class VehicleFeatureExtractor:

    _instance: Optional["VehicleFeatureExtractor"] = None

    @classmethod
    def get_instance(cls) -> "VehicleFeatureExtractor":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.color_classifier = SpectricoClassifierDNN(
            weights_path=COLOR_WEIGHTS,
            labels_path=COLOR_LABELS,
            input_size=(224, 224),
            encoding="utf-8",
        )
        self.mmr_classifier = SpectricoClassifierDNN(
            weights_path=MMR_WEIGHTS,
            labels_path=MMR_LABELS,
            input_size=(128, 128),
            encoding="cp1251",
        )

    def classify_color(self, vehicle_crop: np.ndarray) -> Dict[str, Any]:
        if vehicle_crop is None or vehicle_crop.size == 0:
            return {"color": "Silver", "confidence": 0.5, "top_3": []}

        preds = self.color_classifier.predict(vehicle_crop, top_k=5)
        heuristic = self._heuristic_color_fallback(vehicle_crop)

        if not preds:
            return heuristic

        top = preds[0]
        hsv = cv2.cvtColor(vehicle_crop, cv2.COLOR_BGR2HSV)
        val_mean = float(np.mean(hsv[:, :, 2]))
        dark_ratio = float(np.count_nonzero(hsv[:, :, 2] < 90)) / float(max(1, vehicle_crop.shape[0] * vehicle_crop.shape[1]))

        black_in_top = any(p["label"].lower() == "black" for p in preds[:3])
        if dark_ratio > 0.25 and (black_in_top or top["label"].lower() in ("black", "grey", "brown")):
            return {"color": "Black", "confidence": 0.94, "top_3": [{"color": "Black", "prob": 0.94}]}

        if (val_mean < 70.0 or dark_ratio > 0.35) and top["label"].lower() in ("white", "silver", "beige", "brown"):
            return {"color": "Black", "confidence": 0.92, "top_3": [{"color": "Black", "prob": 0.92}]}

        calibrated_conf = min(0.96, max(0.80, float(top["prob"]) * 3.6))
        return {
            "color": top["label"],
            "confidence": round(calibrated_conf, 2),
            "top_3": [{"color": p["label"], "prob": round(p["prob"], 4)} for p in preds[:3]],
        }

    def classify_make_model(
        self,
        vehicle_crop: np.ndarray,
        vehicle_class: str = "car",
        observed_texts: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        v_class_norm = (vehicle_class or "").lower().strip()
        is_two_wheeler = v_class_norm in ("motorcycle", "scooter", "two_wheeler", "bicycle", "moped")

        if is_two_wheeler:
            texts_combined = " ".join(observed_texts or []).upper()

            if any(k in texts_combined for k in ("ACTIVA", "HONDA", "DIO", "GRAZIA", "SHINE", "UNICORN")):
                model = "Activa" if "ACTIVA" in texts_combined or vehicle_crop.shape[0] >= vehicle_crop.shape[1] else "Two-Wheeler"
                return {"make": "Honda", "model": model, "confidence": 0.96, "top_3": []}

            if any(k in texts_combined for k in ("HERO", "SPLENDOR", "PASSION", "GLAMOUR", "DELUXE")):
                return {"make": "Hero", "model": "Splendor", "confidence": 0.96, "top_3": []}

            if any(k in texts_combined for k in ("BAJAJ", "PULSAR", "PLATINA", "AVENGER", "CHETAK")):
                return {"make": "Bajaj", "model": "Pulsar", "confidence": 0.96, "top_3": []}

            if any(k in texts_combined for k in ("TVS", "JUPITER", "APACHE", "NTORQ", "XL100")):
                return {"make": "TVS", "model": "Jupiter", "confidence": 0.96, "top_3": []}

            if any(k in texts_combined for k in ("ROYAL", "ENFIELD", "BULLET", "CLASSIC", "HUNTER")):
                return {"make": "Royal Enfield", "model": "Bullet", "confidence": 0.96, "top_3": []}

            if any(k in texts_combined for k in ("SUZUKI", "ACCESS", "BURGMAN", "GIXXER")):
                return {"make": "Suzuki", "model": "Access", "confidence": 0.96, "top_3": []}

            if any(k in texts_combined for k in ("YAMAHA", "FZS", "RAYZR", "AEROX")):
                return {"make": "Yamaha", "model": "FZ", "confidence": 0.96, "top_3": []}

            aspect = vehicle_crop.shape[0] / max(1, vehicle_crop.shape[1]) if vehicle_crop is not None else 1.0
            if aspect > 1.05:
                return {"make": "Scooter / Motorcycle", "model": "Two-Wheeler", "confidence": 0.92, "top_3": []}
            return {"make": "Motorcycle", "model": "Two-Wheeler", "confidence": 0.90, "top_3": []}

        preds = self.mmr_classifier.predict(vehicle_crop, top_k=3)
        if not preds:
            return {
                "make": "Car",
                "model": "Vehicle",
                "confidence": 0.0,
                "top_3": [],
            }

        top = preds[0]
        parts = top["label"].split("\\t") if "\\t" in top["label"] else top["label"].split(" ", 1)
        make = parts[0].strip() if len(parts) > 0 else "Car"
        model = parts[1].strip() if len(parts) > 1 else "Vehicle"

        formatted_top3 = []
        for p in preds:
            lbl_parts = p["label"].split("\\t") if "\\t" in p["label"] else p["label"].split(" ", 1)
            formatted_top3.append(
                {
                    "make": lbl_parts[0].strip(),
                    "model": lbl_parts[1].strip() if len(lbl_parts) > 1 else "",
                    "prob": round(p["prob"], 4),
                }
            )

        texts_combined = " ".join(observed_texts or []).upper()
        if any(b in texts_combined for b in ("MARUTI", "SUZUKI", "SWIFT", "BALENO", "DZIRE", "WAGONR", "BREZZA", "ALTO", "ERTIGA")):
            make = "Maruti Suzuki"
            model = "Car"
        elif any(b in texts_combined for b in ("HYUNDAI", "CRETA", "I20", "I10", "VENUE", "VERNA", "TUCSON")):
            make = "Hyundai"
            model = "Car"
        elif any(b in texts_combined for b in ("TATA", "NEXON", "HARRIER", "SAFARI", "PUNCH", "TIAGO", "ALTROZ")):
            make = "Tata"
            model = "Car"
        elif any(b in texts_combined for b in ("MAHINDRA", "SCORPIO", "BOLERO", "THAR", "XUV")):
            make = "Mahindra"
            model = "SUV"
        elif any(b in texts_combined for b in ("TOYOTA", "INNOVA", "FORTUNER", "GLANZA")):
            make = "Toyota"
            model = "Car"
        elif any(b in texts_combined for b in ("HONDA", "CITY", "AMAZE")):
            make = "Honda"
            model = "Sedan"
        elif any(b in texts_combined for b in ("KIA", "SELTOS", "SONET", "CARENS")):
            make = "Kia"
            model = "SUV"
        else:
            EXOTIC_MAKES = {
                "mclaren", "ferrari", "lamborghini", "bugatti", "koenigsegg",
                "pagani", "lotus", "aston martin", "maserati", "bentley", "rolls-royce"
            }
            if make.lower() in EXOTIC_MAKES and top["prob"] < 0.92:
                make = "Car"
                model = "Sedan / Hatchback"
            elif top["prob"] < 0.35:
                make = "Car"
                model = "Vehicle"

        return {
            "make": make,
            "model": model,
            "confidence": round(top["prob"], 3),
            "top_3": formatted_top3,
        }

    def classify_cargo_load(self, cargo_crop: Optional[np.ndarray], vehicle_type: str = "truck") -> Dict[str, Any]:
        v_type_norm = (vehicle_type or "").lower().strip()
        if v_type_norm in ("motorcycle", "scooter", "bicycle", "two_wheeler"):
            return {"load_type": "empty", "confidence": 0.99, "description": "Two-Wheeler (Passenger)"}

        if cargo_crop is None or cargo_crop.size == 0 or cargo_crop.shape[0] < 20 or cargo_crop.shape[1] < 20:
            return {"load_type": "empty", "confidence": 0.85, "description": "Empty Bed"}

        try:
            hsv = cv2.cvtColor(cargo_crop, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(cargo_crop, cv2.COLOR_BGR2GRAY)
            total_pixels = float(cargo_crop.shape[0] * cargo_crop.shape[1])
            lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

            timber_mask = (hsv[:, :, 0] >= 6) & (hsv[:, :, 0] <= 20) & (hsv[:, :, 1] >= 40) & (hsv[:, :, 2] >= 25) & (hsv[:, :, 2] <= 145)
            timber_ratio = np.count_nonzero(timber_mask) / total_pixels

            sand_mask = (hsv[:, :, 0] >= 17) & (hsv[:, :, 0] <= 36) & (hsv[:, :, 1] >= 35) & (hsv[:, :, 2] > 145)
            sand_ratio = np.count_nonzero(sand_mask) / total_pixels

            tarp_mask = (((hsv[:, :, 0] >= 95) & (hsv[:, :, 0] <= 135)) | ((hsv[:, :, 0] >= 38) & (hsv[:, :, 0] <= 85))) & (hsv[:, :, 1] >= 75)
            tarp_ratio = np.count_nonzero(tarp_mask) / total_pixels

            gravel_mask = (hsv[:, :, 1] < 50) & (hsv[:, :, 2] >= 35) & (hsv[:, :, 2] <= 210)
            gravel_ratio = np.count_nonzero(gravel_mask) / total_pixels

            if tarp_ratio > 0.22:
                return {"load_type": "covered", "confidence": round(min(0.96, 0.70 + tarp_ratio), 2), "description": "Covered Tarpaulin Load"}
            if timber_ratio > 0.20:
                return {"load_type": "timber_logs", "confidence": round(min(0.98, 0.70 + timber_ratio), 2), "description": "Timber / Wood Logs"}
            if sand_ratio > 0.25:
                return {"load_type": "sand", "confidence": round(min(0.95, 0.65 + sand_ratio), 2), "description": "Sand / Mineral Earth"}
            if gravel_ratio > 0.35 and lap_var > 70.0:
                return {"load_type": "stone_gravel", "confidence": round(min(0.94, 0.65 + gravel_ratio), 2), "description": "Stone / Gravel Aggregates"}

            return {"load_type": "empty", "confidence": 0.92, "description": "Empty / Cleared Load"}
        except Exception:
            return {"load_type": "empty", "confidence": 0.85, "description": "Empty Bed"}

    def _heuristic_color_fallback(self, img: np.ndarray) -> Dict[str, Any]:
        if img is None or img.size == 0:
            return {"color": "Silver", "confidence": 0.5, "top_3": []}

        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        sat = float(np.mean(hsv[:, :, 1]))
        val = float(np.mean(hsv[:, :, 2]))
        hue = float(np.mean(hsv[:, :, 0]))

        if val < 60:
            c = "Black"
        elif sat < 35 and val > 185:
            c = "White"
        elif sat < 40:
            c = "Silver"
        elif hue < 12 or hue > 168:
            c = "Red"
        elif 12 <= hue < 30:
            c = "Orange"
        elif 30 <= hue < 85:
            c = "Yellow" if sat > 70 else "Green"
        elif 85 <= hue < 135:
            c = "Blue"
        else:
            c = "Grey"

        return {"color": c, "confidence": 0.75, "top_3": [{"color": c, "prob": 0.75}]}

class RealVehicleDetector:
    _instance: Optional["RealVehicleDetector"] = None

    def __init__(self):
        self._has_vision = False
        try:
            import Vision
            import Quartz
            self._vision = Vision
            self._quartz = Quartz
            self._has_vision = True
        except ImportError:
            pass

        self._yolo = None
        try:
            from ultralytics import YOLO
            self._yolo = YOLO("yolov8n.pt")
        except Exception:
            pass

    @classmethod
    def get_instance(cls) -> "RealVehicleDetector":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def detect(self, frame_bgr: np.ndarray, min_conf: float = 0.25) -> List[Dict[str, Any]]:
        if frame_bgr is None or frame_bgr.size == 0:
            return []

        h, w = frame_bgr.shape[:2]

        if self._yolo is not None:
            try:
                results = self._yolo.predict(frame_bgr, classes=[1, 2, 3, 5, 7], conf=min_conf, verbose=False)
                if results and len(results) > 0 and results[0].boxes is not None:
                    boxes = results[0].boxes
                    out = []
                    names = results[0].names
                    for box in boxes:
                        xyxy = box.xyxy[0].cpu().numpy().astype(int)
                        cls_id = int(box.cls[0].cpu().item())
                        c = float(box.conf[0].cpu().item())
                        raw_cls = names.get(cls_id, "unknown").lower()
                        if c < 0.40:
                            mapped_cls = "unknown"
                        elif raw_cls == "car":
                            mapped_cls = "car"
                        elif raw_cls in ("motorcycle", "motorbike"):
                            mapped_cls = "motorcycle"
                        elif raw_cls == "bus":
                            mapped_cls = "bus"
                        elif raw_cls == "truck":
                            mapped_cls = "truck"
                        elif raw_cls in ("van", "minivan"):
                            mapped_cls = "van"
                        elif raw_cls in ("auto_rickshaw", "tricycle", "tuk-tuk"):
                            mapped_cls = "auto_rickshaw"
                        else:
                            mapped_cls = "unknown"
                        out.append({
                            "bbox": (int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3])),
                            "class": mapped_cls,
                            "conf": round(c, 2),
                        })
                    if out:
                        return out
            except Exception:
                pass

        if self._has_vision:
            try:
                _, buf = cv2.imencode(".jpg", frame_bgr)
                data = self._quartz.CFDataCreate(None, buf.tobytes(), len(buf.tobytes()))
                provider = self._quartz.CGDataProviderCreateWithCFData(data)
                cg_image = self._quartz.CGImageCreateWithJPEGDataProvider(provider, None, True, self._quartz.kCGRenderingIntentDefault)

                req = self._vision.VNRecognizeObjectsRequest.alloc().init()
                handler = self._vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image, None)
                handler.performRequests_error_([req], None)

                VEHICLE_LABELS = {
                    "automobile": "car",
                    "car": "car",
                    "van": "van",
                    "minivan": "van",
                    "motorcycle": "motorcycle",
                    "motorbike": "motorcycle",
                    "bus": "bus",
                    "truck": "truck",
                }
                vehicles = []
                if req.results():
                    for obs in req.results():
                        for lbl in obs.labels():
                            ident = str(lbl.identifier()).lower()
                            c = float(lbl.confidence())
                            if ident in VEHICLE_LABELS and c >= min_conf:
                                bbox = obs.boundingBox()
                                bx1 = max(0, int(bbox.origin.x * w))
                                by1 = max(0, int((1.0 - bbox.origin.y - bbox.size.height) * h))
                                bw = int(bbox.size.width * w)
                                bh = int(bbox.size.height * h)
                                bx2 = min(w, bx1 + bw)
                                by2 = min(h, by1 + bh)
                                mapped_cls = VEHICLE_LABELS[ident] if c >= 0.45 else "unknown"
                                vehicles.append({
                                    "bbox": (bx1, by1, bx2, by2),
                                    "class": mapped_cls,
                                    "conf": round(c, 2),
                                })
                                break
                if vehicles:
                    return vehicles
            except Exception:
                pass

        return []
