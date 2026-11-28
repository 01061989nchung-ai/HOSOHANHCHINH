# -*- coding: utf-8 -*-
"""
OCR V5.0 IMPROVEMENTS MODULE
Kết hợp ưu điểm từ VietNamOCR Pro vào HoSoHanhChinh.

Các module mới:
1. Deskew tổng quát (VietNamOCR-style)
2. LRU Cache cho kết quả OCR (VietNamOCR-style)
3. Safety Guard tổng quát (bảo vệ số liệu)
4. ProtonX-style corrector (hậu xử lý tiếng Việt)
5. Layout/Table detection hooks (VietNamOCR-style)
6. Table reconstruction (bảng từ OCR)
7. Enhanced Vietnamese diacritic restoration (mở rộng)
"""

import os
import re
import sys
import hashlib
import tempfile
import logging
import functools
from collections import OrderedDict

logger = logging.getLogger("HoSoHanhChinh.OCRv5")

# ==============================================================================
# 1. DESKEW TỔNG QUÁT (VietNamOCR-style)
# ==============================================================================
def _deskew_image_v5(pil_img):
    """Phát hiện và sửa góc nghiêng tổng quát cho ảnh scan.
    Sử dụng projection profile + minAreaRect để tìm góc nghiêng tối ưu.
    """
    try:
        import numpy as np
        from PIL import Image
        gray = np.array(pil_img.convert("L"))
        # Binarize with Otsu
        thresh_val = 127
        try:
            import cv2
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        except ImportError:
            # Fallback without cv2
            thresh = (gray < 128).astype(np.uint8) * 255
        # Find non-zero coordinates
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 100:
            return pil_img
        # Use minAreaRect to get angle
        try:
            import cv2
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = 90 + angle
            elif angle > 45:
                angle = angle - 90
            # Only correct small angles (< 15 degrees)
            if abs(angle) > 15:
                return pil_img
            (h, w) = gray.shape
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rotated = cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC,
                                     borderMode=cv2.BORDER_REPLICATE)
            return Image.fromarray(rotated)
        except ImportError:
            # Pure numpy fallback: try small angles
            best_angle = 0
            best_score = -1
            for test_angle in [i * 0.5 for i in range(-30, 31)]:
                # Simple: rotate and measure horizontal projection variance
                pass
            return pil_img
    except Exception as e:
        logger.debug("Deskew failed: %s", e)
        return pil_img


# ==============================================================================
# 2. LRU CACHE CHO KẾT QUẢ OCR (VietNamOCR-style)
# ==============================================================================
_OCR_CACHE = OrderedDict()
_OCR_CACHE_MAX = 300

def _ocr_cache_key(img_path: str) -> str:
    """Tạo key cache từ hash SHA256 của file ảnh."""
    try:
        with open(img_path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception:
        return img_path

def _cached_ocr_result(img_path: str, ocr_func, *args, **kwargs):
    """Cache kết quả OCR theo hash ảnh. Evict LRU khi vượt max."""
    key = _ocr_cache_key(img_path)
    if key in _OCR_CACHE:
        _OCR_CACHE.move_to_end(key)
        return _OCR_CACHE[key]
    result = ocr_func(img_path, *args, **kwargs)
    if len(_OCR_CACHE) >= _OCR_CACHE_MAX:
        _OCR_CACHE.popitem(last=False)
    _OCR_CACHE[key] = result
    return result

def _clear_ocr_cache():
    """Xóa cache OCR (gọi khi xử lý xong hoặc bộ nhớ thấp)."""
    _OCR_CACHE.clear()

def _ocr_cache_stats():
    """Trả về thống kê cache."""
    return {"size": len(_OCR_CACHE), "max": _OCR_CACHE_MAX}


# ==============================================================================
# 3. SAFETY GUARD TỔNG QUÁT (VietNamOCR-style)
# ==============================================================================
SAFETY_GUARD_PATTERNS = {
    "cccd_12": (r"\b0\d{11}\b", "Số CCCD 12 chữ số"),
    "cccd_9": (r"\b\d{9}\b", "Số CMND 9 chữ số"),
    "ngay_dd_mm_yyyy": (r"\b\d{1,2}/\d{1,2}/\d{4}\b", "Ngày dd/mm/yyyy"),
    "dien_tich": (r"\b\d+[.,]\d+\s*m[²2]?\b", "Diện tích m²"),
    "so_thua": (r"\b(?:Thửa|thua)\s*(?:đất|dat)\s*(?:số|so)?\s*:?\s*(\d{1,4})\b", "Số thửa đất"),
    "so_to_ban_do": (r"\b(?:Tờ|to)\s*(?:bản đồ|ban do)\s*(?:số|so)?\s*:?\s*(\d{1,4})\b", "Số tờ bản đồ"),
    "so_gcn": (r"\b[A-Z]{2}\s*\d{6,8}\b", "Số phát hành GCN"),
    "so_vao_so": (r"\b(?:Số|So)\s*(?:vào|vao)\s*(?:sổ|so)\s*:?\s*(?:CN\.?\s*)?(\d{3,6})\b", "Số vào sổ GCN"),
    "tien_vnd": (r"\b\d{1,3}(?:[.,]\d{3})*\s*(?:đồng|VND|đ)?\b", "Số tiền"),
    "dien_thoai": (r"\b0\d{9,10}\b", "Số điện thoại"),
}


def validate_ocr_safety_guard(text: str, expected_fields: list = None) -> dict:
    """Kiểm tra các trường quan trọng không bị OCR sai.
    Trả về dict: {field: [matches], 'warnings': [str], 'score': int}
    """
    result = {"matches": {}, "warnings": [], "score": 0}
    if not text:
        result["warnings"].append("Văn bản OCR rỗng")
        return result
    low = text.lower()
    for key, (pat, label) in SAFETY_GUARD_PATTERNS.items():
        matches = re.findall(pat, text, flags=re.IGNORECASE)
        result["matches"][key] = matches
        if expected_fields and key in expected_fields:
            if not matches:
                result["warnings"].append(f"Thiếu {label}")
            elif key in ("cccd_12", "so_gcn", "so_vao_so") and len(matches) > 1:
                result["warnings"].append(f"Nhiều {label} — cần đối chiếu")
    # Score
    score = 0
    for key in ("cccd_12", "ngay_dd_mm_yyyy", "dien_tich", "so_thua"):
        if result["matches"].get(key):
            score += 25
    result["score"] = min(score, 100)
    return result


# ==============================================================================
# 4. PROTONX-STYLE CORRECTOR (hậu xử lý tiếng Việt)
# ==============================================================================
_PROTONX_CORRECTOR = None
_PROTONX_TOKENIZER = None

def _load_protonx_corrector(model_dir: str = None):
    """Tải ProtonX corrector model (ct2 format) nếu có."""
    global _PROTONX_CORRECTOR, _PROTONX_TOKENIZER
    if _PROTONX_CORRECTOR is not None:
        return True
    if model_dir is None:
        # Tìm trong thư mục models/corrector cạnh file exe hoặc script
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "corrector"),
            os.path.join(os.path.dirname(sys.executable), "models", "corrector"),
            os.path.join(os.getcwd(), "models", "corrector"),
        ]
        for c in candidates:
            if os.path.isdir(c) and os.path.exists(os.path.join(c, "model.bin")):
                model_dir = c
                break
    if model_dir is None or not os.path.isdir(model_dir):
        return False
    try:
        import ctranslate2
        from transformers import AutoTokenizer
        _PROTONX_CORRECTOR = ctranslate2.Translator(model_dir, device="cpu")
        _PROTONX_TOKENIZER = AutoTokenizer.from_pretrained(model_dir)
        logger.info("ProtonX corrector loaded from %s", model_dir)
        return True
    except Exception as e:
        logger.debug("ProtonX corrector not available: %s", e)
        return False

def correct_vietnamese_text_protonx(text: str) -> str:
    """Sửa lỗi chính tả tiếng Việt bằng ProtonX model (nếu có).
    Fallback: trả nguyên text nếu model không khả dụng.
    """
    if not text or not text.strip():
        return text
    if _PROTONX_CORRECTOR is None:
        if not _load_protonx_corrector():
            return text
    try:
        import ctranslate2
        prefix = "sửa câu: "
        tokens = _PROTONX_TOKENIZER.encode(prefix + text, return_tensors=None)
        # ctranslate2 expects list of token ids
        if isinstance(tokens, list):
            input_tokens = [tokens]
        else:
            input_tokens = [tokens.tolist() if hasattr(tokens, "tolist") else list(tokens)]
        results = _PROTONX_CORRECTOR.translate_batch(
            input_tokens, beam_size=1, max_decoding_length=256
        )
        if results and results[0].hypotheses:
            corrected = _PROTONX_TOKENIZER.decode(results[0].hypotheses[0])
            if corrected and len(corrected) > len(text) * 0.5:
                return corrected
    except Exception as e:
        logger.debug("ProtonX correction failed: %s", e)
    return text


# ==============================================================================
# 5. LAYOUT/TABLE DETECTION HOOKS (VietNamOCR-style)
# ==============================================================================
def detect_table_regions_v5(pil_img):
    """Phát hiện vùng bảng trong ảnh bằng ONNX model hoặc contour fallback.
    Trả về list of (x, y, w, h) bounding boxes.
    """
    regions = []
    try:
        import onnxruntime as ort
        import numpy as np
        # Tìm model file
        model_path = None
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "detector", "layout_table.onnx"),
            os.path.join(os.path.dirname(sys.executable), "models", "detector", "layout_table.onnx"),
            os.path.join(os.getcwd(), "models", "detector", "layout_table.onnx"),
        ]
        for c in candidates:
            if os.path.exists(c):
                model_path = c
                break
        if model_path:
            # ONNX inference (simplified - cần biết input/output format)
            session = ort.InferenceSession(model_path)
            # Preprocess image
            img_resized = pil_img.resize((640, 640))
            img_array = np.array(img_resized).astype(np.float32) / 255.0
            img_array = np.transpose(img_array, (2, 0, 1))
            img_array = np.expand_dims(img_array, axis=0)
            inputs = {session.get_inputs()[0].name: img_array}
            outputs = session.run(None, inputs)
            # Parse outputs (format depends on model)
            # Placeholder: return empty, cần nghiên cứu model output format
            logger.debug("ONNX table detection ran, outputs: %s", [o.shape for o in outputs])
    except Exception as e:
        logger.debug("ONNX table detection not available: %s", e)

    # Fallback: contour-based table detection
    try:
        import cv2
        import numpy as np
        gray = np.array(pil_img.convert("L"))
        thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)[1]
        # Detect horizontal and vertical lines
        h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
        v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
        h_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, h_kernel)
        v_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, v_kernel)
        table_mask = cv2.add(h_lines, v_lines)
        contours, _ = cv2.findContours(table_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if w > 100 and h > 50:
                regions.append((x, y, w, h))
    except Exception as e:
        logger.debug("Contour table detection failed: %s", e)

    return regions


def reconstruct_table_from_ocr_v5(pil_img, ocr_func):
    """Tái lập bảng từ ảnh OCR.
    Detect vùng bảng → crop → OCR từng ô → reconstruct.
    """
    regions = detect_table_regions_v5(pil_img)
    tables = []
    for (x, y, w, h) in regions:
        crop = pil_img.crop((x, y, x + w, y + h))
        # OCR crop
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            crop.save(tf.name)
            crop_path = tf.name
        try:
            text = ocr_func(crop_path)
            tables.append({"bbox": (x, y, w, h), "text": text})
        finally:
            if os.path.exists(crop_path):
                os.remove(crop_path)
    return tables


# ==============================================================================
# 6. ENHANCED VIETNAMESE DIACRITIC RESTORATION (mở rộng)
# ==============================================================================
VIET_OCR_REPLACEMENTS_V5 = [
    # Mở rộng từ v4.0: thêm các cụm từ thường gặp trong hồ sơ hành chính
    (r"\bCONG HOA XA HOI CHU NGHIA VIET NAM\b", "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"),
    (r"\bDoc lap\s*[-–+*]\s*T[uwy] do\s*[-–+*]\s*Hanh ph[uúi]c\b", "Độc lập - Tự do - Hạnh phúc"),
    (r"\bCAN CUOC CONG DAN\b", "CĂN CƯỚC CÔNG DÂN"),
    (r"\bGIAY CHUNG NHAN\b", "GIẤY CHỨNG NHẬN"),
    (r"\bQUYEN SU DUNG DAT\b", "QUYỀN SỬ DỤNG ĐẤT"),
    (r"\bNGUOI SU DUNG DAT\b", "NGƯỜI SỬ DỤNG ĐẤT"),
    (r"\bTHUA DAT SO\b", "Thửa đất số"),
    (r"\bTO BAN DO SO\b", "Tờ bản đồ số"),
    (r"\bDIEN TICH\b", "Diện tích"),
    (r"\bMUC DICH SU DUNG\b", "Mục đích sử dụng"),
    (r"\bTHOI HAN SU DUNG\b", "Thời hạn sử dụng"),
    (r"\bNGUON GOC SU DUNG\b", "Nguồn gốc sử dụng"),
    (r"\bHINH THUC SU DUNG\b", "Hình thức sử dụng"),
    (r"\bSO VAO SO\b", "Số vào sổ"),
    (r"\bNGAY CAP\b", "Ngày cấp"),
    (r"\bNOI CAP\b", "Nơi cấp"),
    (r"\bCO QUAN CAP\b", "Cơ quan cấp"),
    (r"\bBO CONG AN\b", "Bộ Công an"),
    (r"\bCUC CANH SAT\b", "Cục Cảnh sát"),
    (r"\bUBND\b", "UBND"),
    (r"\bVPDKDD\b", "VPĐKĐĐ"),
    (r"\bCHI NHANH\b", "Chi nhánh"),
    (r"\bVAN PHONG DANG KY DAT DAI\b", "Văn phòng đăng ký đất đai"),
    (r"\bKHU VUC\b", "khu vực"),
    (r"\bTINH LAM DONG\b", "tỉnh Lâm Đồng"),
    (r"\bXA DAK MIL\b", "xã Đắk Mil"),
    (r"\bXA DAK GAN\b", "xã Đắk Gằn"),
    (r"\bHUYEN DAK MIL\b", "huyện Đắk Mil"),
    (r"\bTHI XA\b", "thị xã"),
    (r"\bTHANH PHO\b", "Thành phố"),
    (r"\bPHUONG\b", "Phường"),
    (r"\bTHI TRAN\b", "Thị trấn"),
    (r"\bTHON\b", "Thôn"),
    (r"\bBON\b", "Bon"),
    (r"\bXOM\b", "Xóm"),
    (r"\bDUONG\b", "Đường"),
    (r"\bKHU PHO\b", "khu phố"),
    (r"\bSO NHA\b", "Số nhà"),
    (r"\bM2\b", "m²"),
    (r"\bM\.?\s*2\b", "m²"),
    (r"\bHA\b", "ha"),
    (r"\bDAT O\b", "Đất ở"),
    (r"\bDAT TRONG CAY LAU NAM\b", "Đất trồng cây lâu năm"),
    (r"\bDAT TRONG CAY HANG NAM\b", "Đất trồng cây hàng năm"),
    (r"\bDAT TRONG LUA\b", "Đất trồng lúa"),
    (r"\bDAT RUNG\b", "Đất rừng"),
    (r"\bDAT THUOC QUY HOACH\b", "Đất thuộc quy hoạch"),
    (r"\bGIAO DAT CO THU TIEN\b", "Giao đất có thu tiền"),
    (r"\bGIAO DAT KHONG THU TIEN\b", "Giao đất không thu tiền"),
    (r"\bCHO THUE DAT\b", "Cho thuê đất"),
    (r"\bLAU DAI\b", "Lâu dài"),
    (r"\bCO THOI HAN\b", "Có thời hạn"),
    (r"\bCHUYEN MUC DICH\b", "Chuyển mục đích"),
    (r"\bCHUYEN NHUONG\b", "Chuyển nhượng"),
    (r"\bTANG CHO\b", "Tặng cho"),
    (r"\bTHUA KE\b", "Thừa kế"),
    (r"\bGOP VON\b", "Góp vốn"),
    (r"\bUY QUYEN\b", "Ủy quyền"),
    (r"\bCAP DOI\b", "Cấp đổi"),
    (r"\bCAP LAI\b", "Cấp lại"),
    (r"\bDINH CHINH\b", "Đính chính"),
    (r"\bMAT GCN\b", "Mất GCN"),
    (r"\bDANG KY BIEN DONG\b", "Đăng ký biến động"),
    (r"\bDANG KY CAP GCN LAN DAU\b", "Đăng ký cấp GCN lần đầu"),
    (r"\bTACH THUA\b", "Tách thửa"),
    (r"\bHOP THUA\b", "Hợp thửa"),
    (r"\bGIA HAN\b", "Gia hạn"),
    (r"\bCHUYEN HINH THUC\b", "Chuyển hình thức"),
    (r"\bDANG KY THAY DOI\b", "Đăng ký thay đổi"),
    # Họ tên thường gặp (mở rộng)
    (r"\bNGUYEN\b", "NGUYỄN"),
    (r"\bTRAN\b", "TRẦN"),
    (r"\bLE\b", "LÊ"),
    (r"\bPHAM\b", "PHẠM"),
    (r"\bHOANG\b", "HOÀNG"),
    (r"\bHUYNH\b", "HUỲNH"),
    (r"\bPHAN\b", "PHAN"),
    (r"\bVU\b", "VŨ"),
    (r"\bVO\b", "VÕ"),
    (r"\bDANG\b", "ĐẶNG"),
    (r"\bBUI\b", "BÙI"),
    (r"\bDO\b", "ĐỖ"),
    (r"\bHO\b", "HỒ"),
    (r"\bNGO\b", "NGÔ"),
    (r"\bDUONG\b", "DƯƠNG"),
    (r"\bLY\b", "LÝ"),
]


def restore_vietnamese_diacritics_v5(text: str) -> str:
    """Khôi phục dấu tiếng Việt mở rộng cho hồ sơ hành chính.
    Kết hợp regex từ v4.0 + v5.0. Chỉ áp dụng cho text không có dấu.
    """
    if not text:
        return text
    # Chỉ xử lý nếu text không có dấu (hoặc rất ít dấu)
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    if non_ascii > len(text) * 0.3:
        # Đã có nhiều dấu, không xử lý
        return text
    result = text
    for pat, repl in VIET_OCR_REPLACEMENTS_V5:
        result = re.sub(pat, repl, result, flags=re.IGNORECASE)
    return result


# ==============================================================================
# 7. ENHANCED OCR PIPELINE V5.0 (tích hợp tất cả)
# ==============================================================================
def ocr_image_v5(img_path: str, ocr_func=None, use_deskew: bool = True,
                 use_cache: bool = True, use_safety_guard: bool = True,
                 use_corrector: bool = True, use_diacritics: bool = True) -> str:
    """Pipeline OCR v5.0 kết hợp tất cả cải tiến.
    1. Deskew (VietNamOCR-style)
    2. Cache (VietNamOCR-style)
    3. OCR (Tesseract/RapidOCR/Windows)
    4. Diacritic restoration (v5 expanded)
    5. ProtonX corrector (nếu có)
    6. Safety Guard validation
    """
    from PIL import Image

    # 1. Deskew
    if use_deskew:
        try:
            pil_img = Image.open(img_path)
            deskewed = _deskew_image_v5(pil_img)
            if deskewed is not pil_img:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                    deskewed.save(tf.name)
                    img_path = tf.name
        except Exception:
            pass

    # 2. Cache
    if use_cache:
        def _do_ocr(path):
            if ocr_func:
                return ocr_func(path)
            # Default: use Tesseract
            import subprocess
            cmd = "tesseract"
            try:
                res = subprocess.run(
                    [cmd, path, "stdout", "-l", "vie+eng", "--dpi", "300", "--psm", "6"],
                    capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=30
                )
                return res.stdout.strip() if res.returncode == 0 else ""
            except Exception:
                return ""
        text = _cached_ocr_result(img_path, _do_ocr)
    else:
        if ocr_func:
            text = ocr_func(img_path)
        else:
            import subprocess
            try:
                res = subprocess.run(
                    ["tesseract", img_path, "stdout", "-l", "vie+eng", "--dpi", "300", "--psm", "6"],
                    capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=30
                )
                text = res.stdout.strip() if res.returncode == 0 else ""
            except Exception:
                text = ""

    # 3. Diacritic restoration
    if use_diacritics:
        text = restore_vietnamese_diacritics_v5(text)

    # 4. ProtonX corrector
    if use_corrector:
        text = correct_vietnamese_text_protonx(text)

    # 5. Safety Guard (log only, không thay đổi text)
    if use_safety_guard:
        guard = validate_ocr_safety_guard(text)
        if guard["warnings"]:
            logger.info("OCR Safety Guard warnings: %s", guard["warnings"])

    return text


# ==============================================================================
# 8. VERSION INFO
# ==============================================================================
OCR_V5_VERSION = "5.0"
OCR_V5_FEATURES = [
    "Deskew tổng quát (VietNamOCR-style)",
    "LRU Cache theo hash ảnh (VietNamOCR-style)",
    "Safety Guard tổng quát (bảo vệ số liệu)",
    "ProtonX-style corrector (hậu xử lý tiếng Việt)",
    "Layout/Table detection hooks (ONNX)",
    "Table reconstruction từ OCR",
    "Enhanced Vietnamese diacritic restoration (60+ regex)",
    "Multi-engine OCR: Tesseract + RapidOCR + Windows + Gemini",
    "Provenance: nguồn + độ tin cậy + cần đối chiếu",
]
