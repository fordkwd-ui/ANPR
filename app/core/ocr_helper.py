import io
import random
import re
from typing import Optional, Tuple

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from app.core.plate import fix_optical_plate_confusion, normalize_plate, validate_plate
from app.models.detection import LoadType, VehicleType, normalize_vehicle_type


def _run_apple_vision_ocr(image_rgb) -> list[tuple[str, float, tuple[int, int, int, int]]]:
    try:
        import Cocoa, Quartz, Vision
        buf = io.BytesIO()
        image_rgb.save(buf, format="JPEG", quality=95)
        jpeg_bytes = buf.getvalue()
        w, h = image_rgb.size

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
        return []


def _run_tesseract_ocr(image_rgb) -> list[tuple[str, float, tuple[int, int, int, int]]]:
    try:
        import pytesseract
        data = pytesseract.image_to_data(image_rgb, output_type=pytesseract.Output.DICT)
        results = []
        n = len(data["text"])
        for i in range(n):
            t = str(data["text"][i]).strip().upper()
            if not t:
                continue
            try:
                c = float(data["conf"][i]) / 100.0
            except Exception:
                c = 0.80
            x = data["left"][i]
            y = data["top"][i]
            w = data["width"][i]
            h = data["height"][i]
            results.append((t, c, (x, y, x + w, y + h)))
        return results
    except Exception:
        return []


def _extract_candidate_from_tokens(
    ocr_results: list[tuple[str, float, tuple[int, int, int, int]]],
) -> Tuple[Optional[str], float, Optional[Tuple[int, int, int, int]], bool]:
    for text, conf, bbox in ocr_results:
        cleaned = re.sub(r"[^A-Z0-9]", "", text)
        if len(cleaned) >= 8:
            fixed = fix_optical_plate_confusion(cleaned)
            norm = normalize_plate(fixed)
            if validate_plate(norm):
                has_noise = bool(re.search(r"[^A-Z0-9.\- ]", text))
                return norm, max(conf, 0.92), bbox, has_noise

    if len(ocr_results) >= 2:
        filtered = [
            (r[0], re.sub(r"[^A-Z0-9]", "", r[0]), r[1], r[2])
            for r in ocr_results
        ]
        filtered = [
            x for x in filtered
            if len(x[1]) >= 2 and x[1] not in {"IND", "INDIA", "IN"}
        ]
        for i in range(len(filtered)):
            for j in range(i + 1, min(len(filtered), i + 4)):
                comb = filtered[i][1] + filtered[j][1]
                fixed = fix_optical_plate_confusion(comb)
                norm = normalize_plate(fixed)
                if validate_plate(norm):
                    conf = round(max(0.90, min(filtered[i][2], filtered[j][2])), 3)
                    b1, b2 = filtered[i][3], filtered[j][3]
                    union_box = (
                        min(b1[0], b2[0]),
                        min(b1[1], b2[1]),
                        max(b1[2], b2[2]),
                        max(b1[3], b2[3]),
                    )
                    has_noise = bool(
                        re.search(r"[^A-Z0-9.\- ]", filtered[i][0])
                        or re.search(r"[^A-Z0-9.\- ]", filtered[j][0])
                    )
                    return norm, conf, union_box, has_noise

    return None, 0.0, None, False


def _detect_primary_vehicle(img_rgb) -> Optional[dict]:
    try:
        import cv2
        import numpy as np
        from edge.vehicle_tracker_adapter import RealVehicleDetector
    except Exception:
        return None

    bgr = cv2.cvtColor(np.array(img_rgb), cv2.COLOR_RGB2BGR)
    detector = getattr(_detect_primary_vehicle, "_detector", None)
    if detector is None:
        detector = RealVehicleDetector()
        _detect_primary_vehicle._detector = detector

    dets = detector.detect(bgr, min_conf=0.35)
    if not dets:
        return None
    best = max(
        dets,
        key=lambda d: max(1, (d["bbox"][2] - d["bbox"][0]) * (d["bbox"][3] - d["bbox"][1])) * (0.5 + d.get("conf", 0.0)),
    )
    return best


def process_mobile_photo_capture(
    photo_bytes: bytes,
    user_plate: Optional[str] = None,
    cargo_bytes: Optional[bytes] = None,
    user_vehicle_type: Optional[str] = None,
    user_load_type: Optional[str] = None,
    user_color: Optional[str] = None,
) -> dict:
    if not HAS_PIL:
        p_raw = user_plate or f"PASS-{random.randint(1000, 9999)}"
        v_type = normalize_vehicle_type(user_vehicle_type)
        l_type = LoadType(user_load_type) if user_load_type in [l.value for l in LoadType] else LoadType.EMPTY
        return {
            "plate_raw": p_raw,
            "plate_conf": 0.85,
            "plate_valid": validate_plate(normalize_plate(p_raw)),
            "vehicle_type": v_type,
            "vehicle_type_confidence": None,
            "vehicle_color": user_color or "white",
            "load_type": l_type,
            "plate_bytes": photo_bytes,
            "scene_bytes": photo_bytes,
            "cargo_bytes": cargo_bytes or photo_bytes,
        }

    raw_img = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
    try:
        img = ImageOps.exif_transpose(raw_img)
    except Exception:
        img = raw_img

    w, h = img.size
    max_dim = 2560
    if max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
        w, h = img.size

    veh_det = _detect_primary_vehicle(img)

    detected_plate = None
    detected_conf = 0.0
    detected_bbox = None

    if user_plate and user_plate.strip():
        cleaned_up = user_plate.strip().upper()
        detected_plate = normalize_plate(cleaned_up)
        detected_conf = 0.99
    else:
        ocr_results = _run_apple_vision_ocr(img)
        if not ocr_results:
            ocr_results = _run_tesseract_ocr(img)

        detected_plate, detected_conf, detected_bbox, has_noise = _extract_candidate_from_tokens(ocr_results)

        if detected_bbox and has_noise:
            bx1, by1, bx2, by2 = detected_bbox
            pad_x = max(8, int((bx2 - bx1) * 0.25))
            pad_y = max(8, int((by2 - by1) * 0.25))
            zx1 = max(0, bx1 - pad_x)
            zy1 = max(0, by1 - pad_y)
            zx2 = min(w, bx2 + pad_x)
            zy2 = min(h, by2 + pad_y)
            if zx2 > zx1 and zy2 > zy1:
                zoom_crop = img.crop((zx1, zy1, zx2, zy2))
                zoom_img = zoom_crop.resize(
                    (max(1, zoom_crop.width * 3), max(1, zoom_crop.height * 3)),
                    Image.Resampling.BICUBIC,
                )
                zoom_ocr = _run_apple_vision_ocr(zoom_img) or _run_tesseract_ocr(zoom_img)
                z_plate, z_conf, _, z_noise = _extract_candidate_from_tokens(zoom_ocr)
                if z_plate and not z_noise:
                    detected_plate = z_plate
                    detected_conf = max(detected_conf, z_conf)

    if not detected_plate:
        random_suffix = random.randint(1000, 9999)
        detected_plate = f"PASS-{random_suffix}"
        detected_conf = 0.70
        is_valid = False
    else:
        is_valid = validate_plate(detected_plate)

    v_type_conf = None
    if user_vehicle_type and normalize_vehicle_type(user_vehicle_type) != VehicleType.UNKNOWN:
        v_type = normalize_vehicle_type(user_vehicle_type)
    elif veh_det and veh_det.get("class"):
        v_type = normalize_vehicle_type(veh_det["class"])
        raw_c = veh_det.get("conf")
        v_type_conf = round(float(raw_c), 3) if raw_c else None
    else:
        v_type = VehicleType.UNKNOWN

    v_color = user_color or "white"

    if user_load_type and user_load_type in [l.value for l in LoadType]:
        l_type = LoadType(user_load_type)
    else:
        l_type = LoadType.EMPTY if v_type in (VehicleType.CAR, VehicleType.MOTORCYCLE, VehicleType.AUTO_RICKSHAW, VehicleType.VAN) else LoadType.UNKNOWN

    if detected_bbox:
        bx1, by1, bx2, by2 = detected_bbox
        pad_x = int((bx2 - bx1) * 0.20)
        pad_y = int((by2 - by1) * 0.30)
        px1 = max(0, bx1 - pad_x)
        py1 = max(0, by1 - pad_y)
        px2 = min(w, bx2 + pad_x)
        py2 = min(h, by2 + pad_y)
        plate_img = img.crop((px1, py1, px2, py2))
    else:
        plate_img = img.crop((int(w * 0.20), int(h * 0.50), int(w * 0.80), int(h * 0.90)))

    if veh_det and veh_det.get("bbox"):
        vx1, vy1, vx2, vy2 = veh_det["bbox"]
        vw = max(1, vx2 - vx1)
        vh = max(1, vy2 - vy1)
        pad_vx = int(vw * 0.10)
        pad_vy = int(vh * 0.10)
        scene_img = img.crop((max(0, vx1 - pad_vx), max(0, vy1 - pad_vy), min(w, vx2 + pad_vx), min(h, vy2 + pad_vy)))
    else:
        scene_img = img.copy()

    if max(scene_img.size) > 1920:
        scene_img.thumbnail((1920, 1080), Image.Resampling.LANCZOS)

    if cargo_bytes:
        raw_cargo = Image.open(io.BytesIO(cargo_bytes)).convert("RGB")
        try:
            cargo_img = ImageOps.exif_transpose(raw_cargo)
        except Exception:
            cargo_img = raw_cargo
    else:
        cargo_img = img.crop((int(w * 0.10), int(h * 0.08), int(w * 0.90), int(h * 0.65)))

    def to_jpeg(pil_img: Image.Image, quality: int = 88) -> bytes:
        buf = io.BytesIO()
        pil_img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue()

    p_bytes = to_jpeg(plate_img, quality=92)
    s_bytes = to_jpeg(scene_img, quality=88)
    c_bytes = to_jpeg(cargo_img, quality=88)

    return {
        "plate_raw": detected_plate,
        "plate_conf": detected_conf,
        "plate_valid": is_valid,
        "vehicle_type": v_type,
        "vehicle_type_confidence": v_type_conf,
        "vehicle_color": v_color,
        "load_type": l_type,
        "plate_bytes": p_bytes,
        "scene_bytes": s_bytes,
        "cargo_bytes": c_bytes,
    }
