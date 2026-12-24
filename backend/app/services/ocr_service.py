"""Document integrity hashing, image quality analysis, EXIF GPS extraction,
REAL local image OCR (RapidOCR ONNX / Tesseract / optional Gemini Vision),
strict multilingual classification, field extraction & document comparison."""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

import numpy as np
import requests
from PIL import ExifTags, Image
from pypdf import PdfReader

from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, TESSERACT_CMD
from .doc_library import SAMPLE_DOC_BY_CODE, SAMPLE_DOCUMENT_LIBRARY
from .gemini_client import gemini_generate_text, gemini_generate_with_file, is_gemini_enabled, parse_json_safely

try:
    import cv2  # type: ignore
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False

TESSERACT_PATH = TESSERACT_CMD if (TESSERACT_CMD and Path(TESSERACT_CMD).exists()) else shutil.which("tesseract")

_RAPID_OCR_INSTANCE = None
_RAPID_OCR_CHECKED = False


def get_rapid_ocr():
    global _RAPID_OCR_INSTANCE, _RAPID_OCR_CHECKED
    if not _RAPID_OCR_CHECKED:
        _RAPID_OCR_CHECKED = True
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore
            _RAPID_OCR_INSTANCE = RapidOCR()
        except Exception:
            _RAPID_OCR_INSTANCE = None
    return _RAPID_OCR_INSTANCE


def get_ocr_capabilities() -> dict[str, Any]:
    rapid_available = False
    try:
        import rapidocr_onnxruntime  # noqa: F401
        rapid_available = True
    except Exception:
        pass
    vision_available = LLM_PROVIDER == "gemini" and bool(LLM_API_KEY)
    return {
        "rapidocr_available": rapid_available,
        "tesseract_available": bool(TESSERACT_PATH),
        "vision_llm_available": vision_available,
        "pdf_text_extraction": True,
        "image_quality_exif": True,
        "active_image_ocr": (
            "gemini_vision" if vision_available else
            ("rapidocr_onnxruntime" if rapid_available else ("tesseract_local" if TESSERACT_PATH else "none"))
        ),
    }


# Strong, header/instrument-specific patterns to minimize false positives on prose PDFs
DOC_SIGNATURES: dict[str, dict[str, Any]] = {
    "encumbrance_certificate": {
        "strong": [r"encumbrance\s+certificate", r"\bform\s*[- ]?1[56]\b", r"ಋಣಭಾರ\s*ಪ್ರಮಾಣಪತ್ರ", r"nil\s+encumbrance"],
        "weak": [r"\bencumbrance\b", r"sub-?registrar", r"search\s+period", r"mortgage"],
    },
    "rtc_pahani": {
        "strong": [r"record\s+of\s+rights.*tenancy", r"\brtc\s*/\s*pahani\b", r"ಪಹಣಿ", r"ಆರ್‌ಟಿಸಿ", r"ಖಾತೆದಾರ"],
        "weak": [r"\brtc\b", r"\bpahani\b", r"\bsurnoc\b", r"\bhissa\b", r"\bbhoomi\b", r"khatedar", r"kharab"],
    },
    "mutation_extract": {
        "strong": [r"mutation\s+register", r"mutation\s+extract", r"ಮ್ಯುಟೇಶನ್\s*ದಾಖಲೆ", r"\bm\.?\s*r\.?\s*no\.?\s*[:\-]?\s*[a-z0-9/]+"],
        "weak": [r"mutation\s+order", r"tahsildar", r"revenue\s+inspector"],
    },
    "mutation_status": {
        "strong": [r"mutation\s+status", r"pending\s+mutation"],
        "weak": [r"objection\s+period", r"bhoomi"],
    },
    "sale_deed": {
        "strong": [r"\bsale\s+deed\b", r"deed\s+of\s+sale", r"absolute\s+sale\s+deed", r"ಕ್ರಯ\s*ಪತ್ರ", r"विक्रय\s*पत्र"],
        "weak": [r"\bvendor\b", r"\bvendee\b", r"consideration", r"sub-?registrar", r"schedule\s+property", r"four\s+boundaries"],
    },
    "parent_deed": {
        "strong": [r"mother\s+deed", r"parent\s+deed", r"ಮೂಲ\s*ಪತ್ರ"],
        "weak": [r"title\s+deed", r"vendor", r"vendee"],
    },
    "khata": {
        "strong": [r"khata\s+certificate", r"khata\s+extract", r"e-?swathu", r"\bform\s*(?:9|11)\b", r"ಖಾತಾ\s*ಪ್ರಮಾಣಪತ್ರ"],
        "weak": [r"\bkhata\b", r"\bpid\s*(?:no|number)?\s*[:#]"],
    },
    "survey_sketch": {
        "strong": [r"survey\s+sketch", r"\b11\s*e\s*sketch\b", r"ಸರ್ವೇ\s*ನಕ್ಷೆ"],
        "weak": [r"\bmojini\b", r"\bsslr\b", r"licensed\s+surveyor"],
    },
    "tippani": {
        "strong": [r"\btippani\b", r"ಟಿಪ್ಪಣಿ"],
        "weak": [r"survey", r"chain\s+measurement"],
    },
    "akarband": {
        "strong": [r"\bakarband\b", r"ಆಕಾರಬಂದ್"],
        "weak": [r"kharab", r"assessment", r"total\s+extent"],
    },
    "hissa_phodi": {
        "strong": [r"\bphodi\b", r"\bhissa\s+record", r"ಹಿಸ್ಸಾ", r"ಫೋಡಿ"],
        "weak": [r"sub-?division", r"survey"],
    },
    "land_conversion": {
        "strong": [r"land\s+conversion\s+order", r"\bdc\s+conversion\b", r"section\s*95\s+of\s+the\s+karnataka\s+land\s+revenue", r"ಭೂ\s*ಪರಿವರ್ತನೆ"],
        "weak": [r"non-?agricultural", r"deputy\s+commissioner", r"conversion\s+fine"],
    },
    "gda_layout": {
        "strong": [r"gulbarga\s+development\s+authority", r"\bgda\s+layout\b", r"ಜಿಡಿಎ\s*ಲೇಔಟ್"],
        "weak": [r"\bgda\b", r"kalaburagi", r"plot\s+no"],
    },
    "layout_approval": {
        "strong": [r"layout\s+approval\s+order", r"plot\s+release\s+order", r"approved\s+layout\s+plan", r"ಲೇಔಟ್\s*ಅನುಮೋದನೆ"],
        "weak": [r"\bdtcp\b", r"release\s+order", r"civic\s+amenity", r"sanctioned\s+layout"],
    },
    "tax_receipt": {
        "strong": [r"tax\s+paid\s+receipt", r"property\s+tax\s+receipt", r"ತೆರಿಗೆ\s*ಪಾವತಿ\s*ರಸೀದಿ", r"कर\s*रसीद"],
        "weak": [r"receipt\s+no", r"kandaya", r"assessment\s+year"],
    },
    "partition_deed": {
        "strong": [r"partition\s+deed", r"deed\s+of\s+partition", r"ವಿಭಾಗ\s*ಪತ್ರ", r"बंटवारा\s*पत्र"],
        "weak": [r"coparcener", r"share\s+allotted", r"schedule\s+[a-d]"],
    },
    "gift_deed": {
        "strong": [r"gift\s+deed", r"deed\s+of\s+gift", r"ದಾನ\s*ಪತ್ರ", r"दान\s*पत्र"],
        "weak": [r"\bdonor\b", r"\bdonee\b", r"love\s+and\s+affection"],
    },
    "release_deed": {
        "strong": [r"release\s+deed", r"relinquishment\s+deed", r"ಹಕ್ಕು\s*ಬಿಡುಗಡೆ\s*ಪತ್ರ"],
        "weak": [r"releasor", r"releasee", r"relinquish"],
    },
    "will_probate": {
        "strong": [r"last\s+will\s+and\s+testament", r"grant\s+of\s+probate", r"ಉಯಿಲು"],
        "weak": [r"\btestator\b", r"\bprobate\b", r"executor"],
    },
    "legal_heir": {
        "strong": [r"legal\s+heir\s+certificate", r"succession\s+certificate", r"family\s+tree\s+certificate", r"vamshavruksha", r"ವಂಶವೃಕ್ಷ"],
        "weak": [r"survivorship", r"nadakacheri", r"deceased"],
    },
    "power_of_attorney": {
        "strong": [r"general\s+power\s+of\s+attorney", r"special\s+power\s+of\s+attorney", r"power\s+of\s+attorney", r"ಅಧಿಕಾರ\s*ಪತ್ರ", r"मुख्तारनामा"],
        "weak": [r"\bgpa\b", r"\bspa\b", r"attorney\s+holder", r"\bprincipal\b"],
    },
    "court_order": {
        "strong": [r"in\s+the\s+high\s+court\s+of\s+karnataka", r"in\s+the\s+court\s+of\s+the", r"hereby\s+(?:ordered|directed|decreed)", r"ನ್ಯಾಯಾಲಯದ\s*ಆದೇಶ", r"न्यायालय\s*का\s*आदेश"],
        "weak": [r"\bw\.?p\.?\s*no\.?\s*\d+", r"\bo\.?s\.?\s*no\.?\s*\d+", r"petitioner", r"respondent", r"hon'ble"],
    },
    "acquisition_doc": {
        "strong": [r"land\s+acquisition\s+notification", r"preliminary\s+notification", r"final\s+notification", r"ಭೂಸ್ವಾಧೀನ\s*ಅಧಿಸೂಚನೆ"],
        "weak": [r"\bslao\b", r"land\s+acquisition", r"gazette", r"compensation\s+award"],
    },
    "mortgage_release": {
        "strong": [r"discharge\s+deed", r"mortgage\s+release\s+deed", r"re-?conveyance\s+deed", r"ಅಡಮಾನ\s*ಬಿಡುಗಡೆ"],
        "weak": [r"no\s+objection\s+certificate", r"loan\s+closed", r"memorandum\s+of\s+deposit"],
    },
    "building_plan_oc": {
        "strong": [r"occupancy\s+certificate", r"sanctioned\s+building\s+plan", r"completion\s+certificate", r"ಕಟ್ಟಡ\s*ನಕ್ಷೆ"],
        "weak": [r"\brera\b", r"floor\s+area", r"setback"],
    },
    "possession_certificate": {
        "strong": [r"possession\s+certificate", r"ಸ್ವಾಧೀನ\s*ಪ್ರಮಾಣಪತ್ರ"],
        "weak": [r"handed\s+over\s+possession", r"allotment"],
    },
}

DOC_MULTILINGUAL_SUMMARIES = {
    "kn": {
        "default": "ಇದು ಅಪ್‌ಲೋಡ್ ಮಾಡಿದ ದಾಖಲೆಯ ಪ್ರಾಥಮಿಕ AI ವಿಶ್ಲೇಷಣೆ. OCR ಪಠ್ಯವನ್ನು ಮಾತ್ರ ಆಧರಿಸಿ ದಾಖಲೆ ಅಸಲಿ ಎಂದು ನಿರ್ಧರಿಸಬಾರದು. ಮೂಲ ದಾಖಲೆಯನ್ನು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಮೂಲಗಳು ಮತ್ತು ವಕೀಲರ ಮೂಲಕ ಪರಿಶೀಲಿಸಿ.",
        "sale_deed": "ಕ್ರಯ ಪತ್ರವು ಮಾರಾಟಗಾರರಿಂದ ಖರೀದಿದಾರರಿಗೆ ಆಸ್ತಿ ಹಕ್ಕುಗಳ ವರ್ಗಾವಣೆಯನ್ನು ದಾಖಲಿಸುವ ನೋಂದಾಯಿತ ಪತ್ರ. ಸರ್ವೇ ಸಂಖ್ಯೆ, ವಿಸ್ತೀರ್ಣ, ಗಡಿಗಳು ಮತ್ತು ಮೂಲ ಪತ್ರದ ಸರಪಳಿಯನ್ನು ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
        "rtc_pahani": "ಆರ್‌ಟಿಸಿ / ಪಹಣಿಯು ಭೂಮಿ ಕಂದಾಯ ದಾಖಲೆಯಾಗಿದೆ. ಕಾಲಂ 9 (ಖಾತೆದಾರರು) ಮತ್ತು ಕಾಲಂ 11 (ಸಾಲ/ತಡೆಯಾಜ್ಞೆ/ಭೂಸ್ವಾಧೀನ) ವಿವರಗಳನ್ನು ಭೂಮಿ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ಪರಿಶೀಲಿಸಿ.",
        "encumbrance_certificate": "ಋಣಭಾರ ಪ್ರಮಾಣಪತ್ರ (EC) ನಿರ್ದಿಷ್ಟ ಅವಧಿಯಲ್ಲಿ ನೋಂದಾಯಿತ ವ್ಯವಹಾರಗಳು ಮತ್ತು ಅಡಮಾನಗಳನ್ನು ತೋರಿಸುತ್ತದೆ. 'ಶೂನ್ಯ EC' ಇದ್ದರೂ ದಾಖಲಾಗದ ದಾವೆಗಳು ಇಲ್ಲ ಎಂದು ಖಾತರಿ ನೀಡುವುದಿಲ್ಲ.",
        "gda_layout": "GDA ಲೇಔಟ್ ಅನುಮೋದನೆಯು ಯೋಜನಾ ಮಂಜೂರಾತಿಯನ್ನು ಮಾತ್ರ ತೋರಿಸುತ್ತದೆ; ಇದು ಸ್ವತಃ ಸ್ಪಷ್ಟ ಮಾಲೀಕತ್ವದ ಪುರಾವೆಯಲ್ಲ.",
        "court_order": "ಇದು ನ್ಯಾಯಾಲಯದ ಆದೇಶ ಅಥವಾ ತೀರ್ಪಿನ ದಾಖಲೆಯಂತೆ ಕಾಣುತ್ತದೆ. ಪ್ರಕರಣ ಸಂಖ್ಯೆ ಮತ್ತು ನಿರ್ದೇಶನಗಳನ್ನು eCourts ಅಥವಾ ಮೂಲ ಪ್ರಮಾಣಿತ ಪ್ರತಿಯೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.",
    },
    "hi": {
        "default": "यह अपलोड किए गए दस्तावेज़ का प्रारंभिक AI विश्लेषण है। केवल OCR पठनीयता से दस्तावेज़ की प्रामाणिकता सिद्ध नहीं होती। कृपया आधिकारिक सरकारी स्रोत व अधिवक्ता से सत्यापन कराएँ।",
        "sale_deed": "विक्रय पत्र (Sale Deed) संपत्ति के हस्तांतरण को दर्ज करने वाला पंजीकृत दस्तावेज़ है। सर्वे नंबर, क्षेत्रफल, सीमाएँ और मूल दस्तावेज़ श्रृंखला की जाँच करें।",
        "rtc_pahani": "RTC / पहानी कर्नाटक का राजस्व रिकॉर्ड है। कॉलम 9 और कॉलम 11 की जाँच Bhoomi पोर्टल पर करें। केवल RTC अंतिम स्वामित्व का प्रमाण नहीं है।",
        "encumbrance_certificate": "भारमुक्तता प्रमाणपत्र (EC) खोज अवधि के पंजीकृत लेन-देन और बंधक दर्शाता है। स्वच्छ (Nil) EC भी विवाद-मुक्त होने की गारंटी नहीं है।",
        "gda_layout": "GDA लेआउट अनुमोदन केवल योजना स्वीकृति दर्शाता है, यह स्पष्ट स्वामित्व का प्रमाण नहीं है।",
        "court_order": "यह न्यायालय के आदेश जैसा प्रतीत होता है। कृपया केस संख्या और निर्देशों की प्रमाणित प्रति व eCourts से पुष्टि करें।",
    },
}


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _dms_to_decimal(dms: Any, ref: str) -> Optional[float]:
    try:
        def _val(v):
            if hasattr(v, "numerator") and hasattr(v, "denominator"):
                return float(v.numerator) / float(v.denominator) if v.denominator else 0.0
            if isinstance(v, (tuple, list)) and len(v) == 2:
                return float(v[0]) / float(v[1]) if v[1] else 0.0
            return float(v)
        dec = _val(dms[0]) + _val(dms[1]) / 60.0 + _val(dms[2]) / 3600.0
        ref_clean = str(ref or "").strip().upper()
        if ref_clean in ("S", "W", "B'S'", "B'W'"):
            dec = -dec
        return round(dec, 7)
    except Exception:
        return None


def extract_exif_gps(file_path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "has_gps": False,
        "latitude": None,
        "longitude": None,
        "timestamp": None,
        "camera_model": None,
        "note": "No GPS EXIF metadata found. Messaging apps and screenshots strip GPS tags — try clicking the map, using district presets, or inspecting visible photo clues below.",
    }
    try:
        try:
            import pi_heif  # type: ignore
            pi_heif.register_heif_opener()
        except Exception:
            pass
        with Image.open(file_path) as img:
            exif = img.getexif()
            gps_ifd = None
            timestamp = None
            camera = None
            if exif:
                try:
                    tag_map = {ExifTags.TAGS.get(k, k): v for k, v in exif.items()}
                    timestamp = str(tag_map.get("DateTime") or tag_map.get("DateTimeOriginal") or "").strip() or None
                    make = str(tag_map.get("Make") or "").strip()
                    model = str(tag_map.get("Model") or "").strip()
                    camera = f"{make} {model}".strip() or None
                except Exception:
                    pass
                try:
                    gps_ifd = exif.get_ifd(34853)
                except Exception:
                    gps_ifd = None
            if not gps_ifd and hasattr(img, "_getexif"):
                try:
                    raw = img._getexif() or {}
                    gps_ifd = raw.get(34853)
                    if not timestamp and raw.get(36867):
                        timestamp = str(raw.get(36867))
                except Exception:
                    pass
            result["timestamp"] = timestamp
            result["camera_model"] = camera
            if not gps_ifd:
                return result
            gps_tags = {ExifTags.GPSTAGS.get(k, k): v for k, v in dict(gps_ifd).items()}
            lat_dms = gps_tags.get("GPSLatitude")
            lon_dms = gps_tags.get("GPSLongitude")
            if not lat_dms or not lon_dms:
                return result
            lat = _dms_to_decimal(lat_dms, gps_tags.get("GPSLatitudeRef", "N"))
            lon = _dms_to_decimal(lon_dms, gps_tags.get("GPSLongitudeRef", "E"))
            if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180 and not (lat == 0 and lon == 0):
                result = {
                    "has_gps": True,
                    "latitude": lat,
                    "longitude": lon,
                    "timestamp": timestamp,
                    "camera_model": camera,
                    "note": "GPS coordinates extracted from image EXIF metadata. Verify physically and compare with Dishaank — EXIF tags can be edited.",
                }
    except Exception as exc:
        result["note"] = f"Could not inspect EXIF metadata ({exc.__class__.__name__}). Try JPG/PNG original photo or drop a pin on the map."
    return result


def analyze_image_quality(file_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "readable": True,
        "width": None,
        "height": None,
        "orientation": "unknown",
        "blur_score": None,
        "readability": "good",
        "possible_seal_signature_regions": 0,
        "warnings": [],
    }
    try:
        with Image.open(file_path) as img:
            w, h = img.size
            info["width"] = w
            info["height"] = h
            info["orientation"] = "landscape" if w > h else ("portrait" if h > w else "square")
            if min(w, h) < 400:
                info["readability"] = "low"
                info["warnings"].append("Low image resolution detected — re-capture closer or at higher DPI.")
            if HAS_CV2:
                rgb = np.array(img.convert("RGB"))
                gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
                lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                info["blur_score"] = round(lap_var, 1)
                if lap_var < 60:
                    info["readability"] = "poor_blurry"
                    info["warnings"].append("Image appears blurry (low sharpness score). Human review or re-scan advised.")
                elif lap_var < 120 and info["readability"] == "good":
                    info["readability"] = "moderate"
                    info["warnings"].append("Slightly soft focus — verify OCR digits manually.")

                hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
                blue_mask = cv2.inRange(hsv, np.array([95, 60, 40]), np.array([135, 255, 255]))
                red_mask = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([10, 255, 255]))
                contours, _ = cv2.findContours(cv2.bitwise_or(blue_mask, red_mask), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                seal_hints = sum(1 for c in contours if 400 < cv2.contourArea(c) < (w * h * 0.25))
                info["possible_seal_signature_regions"] = min(seal_hints, 12)
                if seal_hints > 0:
                    info["warnings"].append(
                        f"Detected {min(seal_hints, 12)} possible ink/seal region(s). Visual detection does NOT verify authenticity."
                    )
    except Exception as exc:
        info["readable"] = False
        info["readability"] = "error"
        info["warnings"].append(f"Image analysis error: {exc.__class__.__name__}")
    return info


def _gemini_vision_ocr(file_path: Path, mime_type: str) -> Optional[str]:
    if not is_gemini_enabled():
        return None
    mime = mime_type if (mime_type.startswith("image/") or mime_type == "application/pdf") else (mimetypes.guess_type(str(file_path))[0] or "image/jpeg")
    try:
        prompt = (
            "Transcribe ALL visible text faithfully from this legal/land document (supports English, Kannada, Hindi, and handwritten notes). "
            "Preserve labels, numbers, survey numbers, dates, tables, and seals/stamp descriptions verbatim. "
            "Do NOT guess or fabricate unreadable characters — mark unreadable spots as [unreadable]."
        )
        return gemini_generate_with_file(prompt, file_path.read_bytes(), mime, temperature=0.05, timeout=60)
    except Exception:
        return None


def gemini_analyze_document(text: str, filename: str, declared_doc_type: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Uses Gemini to accurately classify ANY document, extract clean structured fields
    without hallucinating missing values, and explain it in English, Kannada & Hindi."""
    if not is_gemini_enabled() or not text.strip():
        return None

    allowed_codes = [d["code"] for d in SAMPLE_DOCUMENT_LIBRARY] + ["unknown"]
    system_instruction = (
        "You are NyayaSaathi's Karnataka Legal Document Intelligence analyzer. "
        "STRICT RULES: "
        "(1) Classify ONLY into one of the allowed document type codes; if the file is a report, proposal, brochure, RFP, problem statement, or unrelated document, return 'unknown'. "
        "(2) Extract ONLY values literally present in the text — NEVER invent missing survey numbers, names, dates, or registration numbers. "
        "(3) Never claim a document is genuine or fraud-free just because it is readable. "
        "(4) Return valid JSON ONLY."
    )
    prompt = (
        f"Filename: {filename}\n"
        f"User-declared type override: {declared_doc_type or 'none'}\n"
        f"Allowed doc_type codes: {', '.join(allowed_codes)}\n\n"
        f"Document text (excerpt up to 14000 chars):\n{text[:14000]}\n\n"
        "Return a JSON object with exact keys:\n"
        "{\n"
        '  "doc_type": "<one allowed code or unknown>",\n'
        '  "confidence": <number 0.0 to 1.0>,\n'
        '  "extracted_fields": { "<key>": "<exact string from text>" },\n'
        '  "explanation_en": "<clear simple-language English summary of what this specific document actually is, its purpose, and what it does NOT prove>",\n'
        '  "explanation_kn": "<concise Kannada (ಕನ್ನಡ) explanation>",\n'
        '  "explanation_hi": "<concise Hindi (हिन्दी) explanation>",\n'
        '  "warning_flags": ["<specific review flags or missing/inconsistent info>"],\n'
        '  "next_checks": ["<concrete next steps to verify>"]\n'
        "}"
    )
    raw = gemini_generate_text(prompt, system_instruction=system_instruction, temperature=0.1, json_mode=True, timeout=45)
    parsed = parse_json_safely(raw)
    if not isinstance(parsed, dict):
        return None
    dt = str(parsed.get("doc_type") or "unknown").strip()
    if dt not in allowed_codes:
        dt = "unknown"
    try:
        conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.5))))
    except Exception:
        conf = 0.5
    fields = parsed.get("extracted_fields") if isinstance(parsed.get("extracted_fields"), dict) else {}
    # Clean null/empty field entries
    fields = {str(k): str(v).strip() for k, v in fields.items() if v is not None and str(v).strip() and str(v).lower() not in ("null", "none", "n/a", "unknown")}
    warnings = [str(w) for w in (parsed.get("warning_flags") or []) if str(w).strip()]
    warnings.append("Gemini AI classification & OCR readability do NOT prove document authenticity.")
    next_checks = [str(c) for c in (parsed.get("next_checks") or []) if str(c).strip()]
    return {
        "doc_type": dt,
        "confidence": round(conf, 2),
        "extracted_fields": fields,
        "explanation_en": str(parsed.get("explanation_en") or "").strip(),
        "explanation_kn": str(parsed.get("explanation_kn") or "").strip(),
        "explanation_hi": str(parsed.get("explanation_hi") or "").strip(),
        "warning_flags": warnings[:8],
        "next_checks": next_checks[:6],
    }


def _rapidocr_extract(file_path: Path) -> Optional[str]:
    engine = get_rapid_ocr()
    if engine is None:
        return None
    try:
        result, _ = engine(str(file_path))
        if not result:
            return None
        lines = [item[1].strip() for item in result if len(item) >= 2 and str(item[1]).strip()]
        return "\n".join(lines).strip() or None
    except Exception:
        return None


def extract_text_and_pages(file_path: Path, mime_type: str, filename: str) -> tuple[str, list[dict], int, str, dict]:
    ext = Path(filename).suffix.lower()
    page_refs: list[dict] = []
    quality: dict[str, Any] = {"readable": True, "readability": "good", "warnings": []}

    if ext == ".txt":
        text = file_path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
        page_refs.append({"page": 1, "char_count": len(text), "preview": text[:280]})
        return text, page_refs, 1, "plain_text_reader", quality

    if ext == ".pdf" or mime_type == "application/pdf":
        try:
            reader = PdfReader(str(file_path))
            pages_text: list[str] = []
            for idx, page in enumerate(reader.pages, start=1):
                pt = (page.extract_text() or "").strip()
                pages_text.append(f"[Page {idx}]\n{pt}")
                page_refs.append({"page": idx, "char_count": len(pt), "preview": pt[:260]})
            full = "\n\n".join(pages_text).strip()
            total_chars = sum(p["char_count"] for p in page_refs)
            if total_chars < 20:
                vis_pdf_txt = _gemini_vision_ocr(file_path, "application/pdf")
                if vis_pdf_txt:
                    return vis_pdf_txt, [{"page": 1, "char_count": len(vis_pdf_txt), "preview": vis_pdf_txt[:280]}], max(len(reader.pages), 1), "gemini_vision_pdf_ocr", quality
                quality["readability"] = "scanned_image_pdf_no_text_layer"
                quality["warnings"].append(
                    "PDF appears scanned/image-only without an embedded text layer. Convert a page to PNG/JPG to run local RapidOCR or retry Gemini Vision."
                )
            return full, page_refs, max(len(reader.pages), 1), "pypdf_text_extractor", quality
        except Exception as exc:
            quality["readable"] = False
            quality["readability"] = "pdf_parse_error"
            quality["warnings"].append(f"PDF extraction warning: {exc.__class__.__name__}")
            return "", [{"page": 1, "char_count": 0, "preview": ""}], 1, "pypdf_error", quality

    # Image file — run quality + EXIF + REAL OCR chain!
    quality = analyze_image_quality(file_path)
    quality["exif_gps"] = extract_exif_gps(file_path)

    # 1. Optional Gemini Vision OCR (best for Kannada/Hindi/handwritten when user sets key)
    vis_txt = _gemini_vision_ocr(file_path, mime_type)
    if vis_txt:
        page_refs.append({"page": 1, "char_count": len(vis_txt), "preview": vis_txt[:280]})
        return vis_txt, page_refs, 1, "gemini_vision_ocr", quality

    # 2. Local Tesseract OCR if installed
    if TESSERACT_PATH:
        try:
            proc = subprocess.run(
                [TESSERACT_PATH, str(file_path), "stdout", "-l", "eng+kan+hin"],
                capture_output=True, text=True, timeout=30,
            )
            txt = (proc.stdout or "").strip()
            if txt:
                page_refs.append({"page": 1, "char_count": len(txt), "preview": txt[:280]})
                return txt, page_refs, 1, "tesseract_ocr_local", quality
        except Exception:
            pass

    # 3. Local RapidOCR (ONNX Runtime — works completely offline, no API key needed!)
    rapid_txt = _rapidocr_extract(file_path)
    if rapid_txt:
        page_refs.append({"page": 1, "char_count": len(rapid_txt), "preview": rapid_txt[:280]})
        quality["warnings"].append("Text extracted using offline RapidOCR (optimized for English/digits). Verify Kannada/Hindi or handwritten lines manually.")
        return rapid_txt, page_refs, 1, "rapidocr_onnxruntime", quality

    quality["warnings"].append(
        "No text could be extracted from this image. Try a clearer crop, paste visible text, or configure LLM_PROVIDER=gemini + LLM_API_KEY in backend/.env."
    )
    page_refs.append({"page": 1, "char_count": 0, "preview": ""})
    return "", page_refs, 1, "image_quality_only_no_text_detected", quality


def classify_document(text: str, filename: str) -> tuple[str, float]:
    clean_name = filename.replace("_", " ").replace("-", " ").lower()
    clean_text = text.strip()
    header = f"{clean_name}\n{clean_text[:1800]}".lower()
    body = clean_text.lower()

    # Detect non-certificate multi-page prose documents (e.g., RFPs, problem statements, proposals, reports)
    is_long_prose = len(clean_text) > 8000
    prose_markers = sum(
        1 for kw in ["problem statement", "challenge", "department", "proposal", "methodology", "deliverables", "table of contents", "executive summary", "appendix", "background", "objectives"]
        if kw in header or body.count(kw) >= 2
    )
    if is_long_prose and prose_markers >= 3:
        # Only override if an unmistakable certificate/court header literally appears in the first 600 chars
        opening = clean_text[:600].lower()
        strong_opening_hit = any(
            re.search(pat, opening, flags=re.IGNORECASE)
            for dt in ("sale_deed", "encumbrance_certificate", "rtc_pahani", "court_order", "land_conversion", "khata")
            for pat in DOC_SIGNATURES[dt]["strong"]
        )
        if not strong_opening_hit:
            return "unknown", 0.32

    best_type = "unknown"
    best_score = 0.0

    for doc_type, sig in DOC_SIGNATURES.items():
        header_strong = sum(1 for p in sig["strong"] if re.search(p, header, flags=re.IGNORECASE))
        body_strong = sum(1 for p in sig["strong"] if re.search(p, body, flags=re.IGNORECASE))
        weak_hits = sum(1 for p in sig["weak"] if re.search(p, header if is_long_prose else body, flags=re.IGNORECASE))

        # Require at least one strong signature OR 3+ weak signatures on a concise doc
        if header_strong == 0 and body_strong == 0 and (is_long_prose or weak_hits < 3):
            continue

        score = header_strong * 4.0 + body_strong * 1.8 + min(weak_hits, 3) * 0.6
        if is_long_prose and header_strong == 0:
            score *= 0.45
        if score > best_score:
            best_score = score
            best_type = doc_type

    if best_type == "unknown" or best_score < 2.2:
        return "unknown", 0.25 if clean_text else 0.12

    confidence = min(0.95, 0.48 + best_score * 0.075)
    if len(clean_text) < 40:
        confidence = min(confidence, 0.54)
    return best_type, round(confidence, 2)


def extract_fields(text: str, doc_type: str) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if not text.strip():
        return fields

    def _find(pattern: str) -> Optional[str]:
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if not m:
            return None
        val = re.sub(r"\s+", " ", m.group(1)).strip(" :;-,\n\t.")
        return val if val else None

    # Strict label:value patterns to prevent garbage matches inside prose paragraphs
    strict_patterns = {
        "survey_number": r"(?:survey\s*(?:no|number|\.)|sy\.?\s*no\.?|ಸರ್ವೇ\s*ನಂ\.?)\s*[:#\-]\s*([0-9]+(?:/[0-9A-Za-z]+)*)",
        "hissa_number": r"(?:hissa\s*(?:no|number|\.)?)\s*[:#\-]\s*([0-9]+[A-Za-z]?)",
        "surnoc": r"(?:surnoc)\s*[:#\-]\s*([0-9A-Za-z/*]+)",
        "plot_number": r"(?:plot\s*(?:no|number|\.)|site\s*(?:no|number|\.)?)\s*[:#\-]\s*([0-9]+[A-Za-z0-9\-/]*)",
        "registration_no": r"(?:reg(?:istration)?\.?\s*(?:no|number|\.)|doc(?:ument)?\.?\s*no\.?|deed\s*no\.?)\s*[:#\-]\s*([A-Z0-9][A-Z0-9\-/]{3,35})",
        "document_date": r"(?:dated?|executed\s+on|registered\s+on|order\s+date)\s*[:\-]\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}|\d{4}-\d{2}-\d{2})",
        "extent": r"(?:extent|total\s+area|measuring)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:acres?|guntas?|sq\.?\s*ft\.?|sq\.?\s*m\.?|hectares?|sqft|cents?))",
        "consideration": r"(?:consideration|sale\s+value|market\s+value)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([0-9,]{4,16}(?:\.[0-9]{1,2})?)",
        "vendor_or_seller": r"(?:vendor|seller|transferor|executant)\s*[:\-]\s*([A-Z][A-Za-z .]{2,60})",
        "vendee_or_buyer": r"(?:vendee|buyer|transferee|purchaser|claimant)\s*[:\-]\s*([A-Z][A-Za-z .]{2,60})",
        "issuing_authority": r"(?:issued\s+by|issuing\s+authority|sub-?registrar\s+office)\s*[:\-]\s*([A-Za-z][A-Za-z ,.\-]{3,70})",
        "case_number": r"\b((?:W\.?P\.?|O\.?S\.?|R\.?F\.?A\.?|C\.?C\.?|W\.?A\.?|R\.?S\.?A\.?)\s*(?:No\.?)?\s*\d+/\d{4})\b",
        "village": r"(?:^|\n|\s)(?:village|ಗ್ರಾಮ)\s*:\s*([A-Za-z][A-Za-z .]{2,40})",
        "taluk": r"(?:^|\n|\s)(?:taluk|taluka|ತಾಲ್ಲೂಕು)\s*:\s*([A-Za-z][A-Za-z .]{2,40})",
        "district": r"(?:^|\n|\s)(?:district|ಜಿಲ್ಲೆ)\s*:\s*([A-Za-z][A-Za-z .]{2,40})",
        "boundaries_north": r"(?:^|\n)\s*(?:north|ಉತ್ತರ)\s*[:\-]\s*([^\n,;]{3,75})",
        "boundaries_south": r"(?:^|\n)\s*(?:south|ದಕ್ಷಿಣ)\s*[:\-]\s*([^\n,;]{3,75})",
        "boundaries_east": r"(?:^|\n)\s*(?:east|ಪೂರ್ವ)\s*[:\-]\s*([^\n,;]{3,75})",
        "boundaries_west": r"(?:^|\n)\s*(?:west|ಪಶ್ಚಿಮ)\s*[:\-]\s*([^\n,;]{3,75})",
        "ec_period": r"(?:search\s+period|period\s+from)\s*[:\-]?\s*([0-9/\-\.]{6,12}\s*(?:to|\-)\s*[0-9/\-\.]{6,12})",
    }
    for key, pat in strict_patterns.items():
        val = _find(pat)
        if val:
            fields[key] = val

    # Provide useful summary metadata for general/long PDFs where structured deed fields don't apply
    if not fields and len(text.strip()) > 200:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("[Page ") and not re.match(r"^page\s+\d+\s+of\s+\d+$", ln.strip(), re.I)]
        fields["document_heading"] = " | ".join(lines[:4])[:180]
        fields["word_count"] = str(len(text.split()))
        depts = re.findall(r"([A-Z][A-Za-z &]+(?:Department|Authority|Board|Court|Corporation))", text[:6000])
        if depts:
            uniq = list(dict.fromkeys(d.strip() for d in depts))[:5]
            fields["entities_mentioned"] = ", ".join(uniq)
    return fields


def build_document_explanations(doc_type: str, confidence: float, quality: dict, fields: dict) -> tuple[str, str, str, list[str], list[str]]:
    meta = SAMPLE_DOC_BY_CODE.get(doc_type)
    if meta:
        exp_en = (
            f"Identified as **{meta['name']}** ({int(confidence * 100)}% confidence). "
            f"{meta['meaning']} IMPORTANT: {meta['does_not_prove']}"
        )
        next_checks = list(meta.get("details_to_check", []))[:5]
        warnings = list(quality.get("warnings", []))
        warnings.append("OCR readability or classification confidence does NOT prove document authenticity.")
        if confidence < 0.6:
            warnings.append("Low classification confidence — please verify/correct the document type manually.")
        for w in meta.get("warning_signs", [])[:2]:
            warnings.append(f"Review check: {w}")
    else:
        heading = fields.get("document_heading", "")
        if heading:
            exp_en = (
                f"This appears to be a general/multi-section document (NOT a standard Karnataka land certificate or registered deed). "
                f"Opening text: \"{heading}\". You can manually assign a document type if it is a legal certificate or upload a specific deed/RTC/EC."
            )
        else:
            exp_en = (
                "Document type could not be confidently matched to a known Karnataka land/legal certificate. "
                "Verify text extraction below or select the document type manually."
            )
        next_checks = [
            "Review the extracted text preview to confirm OCR accuracy.",
            "Manually assign the document type if this is a specific legal deed, RTC, EC, or court order.",
            "Consult a qualified advocate if the document involves property transfer, notice, or compliance obligation.",
        ]
        warnings = list(quality.get("warnings", []))
        warnings.append("General / unclassified document — human review advised before linking to a checklist.")

    exp_kn = DOC_MULTILINGUAL_SUMMARIES["kn"].get(doc_type, DOC_MULTILINGUAL_SUMMARIES["kn"]["default"])
    exp_hi = DOC_MULTILINGUAL_SUMMARIES["hi"].get(doc_type, DOC_MULTILINGUAL_SUMMARIES["hi"]["default"])
    return exp_en, exp_kn, exp_hi, warnings, next_checks


def compare_document_fields(doc_a: dict, doc_b: dict) -> tuple[list[dict], str]:
    keys = [
        ("survey_number", "Survey Number"),
        ("hissa_number", "Hissa Number"),
        ("plot_number", "Plot Number"),
        ("extent", "Property Extent"),
        ("vendor_or_seller", "Seller / Transferor"),
        ("vendee_or_buyer", "Buyer / Transferee"),
        ("document_date", "Document Date"),
        ("registration_no", "Registration / Ref No"),
        ("village", "Village"),
        ("boundaries_north", "North Boundary"),
        ("boundaries_south", "South Boundary"),
        ("boundaries_east", "East Boundary"),
        ("boundaries_west", "West Boundary"),
    ]
    fa = doc_a.get("extracted_fields") or {}
    fb = doc_b.get("extracted_fields") or {}
    diffs = []
    mismatch_count = 0
    for key, label in keys:
        va = str(fa.get(key) or "").strip()
        vb = str(fb.get(key) or "").strip()
        if not va and not vb:
            continue
        if va and vb:
            same = re.sub(r"\s+", "", va.lower()) == re.sub(r"\s+", "", vb.lower())
            status = "match" if same else "mismatch"
            if not same:
                mismatch_count += 1
        else:
            status = "missing_in_one"
        diffs.append({
            "field": key, "label": label,
            "doc_a_value": va or "(not extracted)", "doc_b_value": vb or "(not extracted)", "status": status,
        })
    if not diffs:
        summary = "No comparable structured fields extracted yet. Edit/add fields on both documents to run comparison."
    elif mismatch_count > 0:
        summary = f"Found {mismatch_count} field mismatch(es) requiring human/advocate review. A mismatch is a review flag, not proof of fraud."
    else:
        summary = "All mutually extracted fields appear consistent. Continue verifying missing fields and official records."
    return diffs, summary
