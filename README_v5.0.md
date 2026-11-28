# HoSoHanhChinh v5.0 — Build & Deploy Guide

## Tổng quan

Phiên bản 5.0 tích hợp ưu điểm từ VietNamOCR Pro vào HoSoHanhChinh:
- Deskew tổng quát (VietNamOCR-style)
- LRU Cache theo hash ảnh
- Safety Guard tổng quát
- ProtonX-style corrector (hậu xử lý tiếng Việt)
- Layout/Table detection hooks (ONNX)
- Table reconstruction từ OCR
- Enhanced Vietnamese diacritic restoration (60+ regex)
- Multi-engine OCR: Tesseract + RapidOCR + Windows Native + Gemini

## Cấu trúc file

```
v5.0/
├── kiem_tra_ho_so_app_v5.0.py   # Source chính (22K+ dòng)
├── ocr_v5_improvements.py        # Module OCR improvements mới
├── hosohanhchinh_android.py      # Android Kivy app với camera
├── build_exe.bat                 # Script build EXE (Windows)
├── buildozer.spec                # Spec build APK (Linux)
├── requirements.txt              # Dependencies Python
├── requirements-ocr.txt          # Dependencies OCR
└── README_v5.0.md                # Hướng dẫn này
```

## Build EXE (Windows)

### Yêu cầu
- Windows 10/11 x64
- Python 3.10+
- pip

### Các bước
1. Cài dependencies:
   ```
   pip install -r requirements.txt
   pip install -r requirements-ocr.txt
   pip install pyinstaller
   ```

2. (Tùy chọn) Tải model từ VietNamOCR Pro package:
   - `models/corrector/` (ProtonX model.bin + tokenizer)
   - `models/detector/layout_table.onnx`
   - `models/structure/slanet-plus.onnx`

3. Chạy build:
   ```
   build_exe.bat
   ```

4. Output: `dist/HoSoHanhChinh_v5.0.exe`

### Lưu ý
- File exe ~100MB (do bundled Python + dependencies)
- Cần Tesseract OCR cài riêng trên máy Windows + gói tiếng Việt (vie)
- (Tùy chọn) RapidOCR, Windows Native OCR tự động phát hiện

## Build APK (Android)

### Yêu cầu
- Linux (Ubuntu/Debian) hoặc WSL2
- Python 3.10+
- buildozer, Android SDK, NDK

### Các bước
1. Cài buildozer:
   ```
   pip install buildozer
   ```

2. Cài Android SDK/NDK (hoặc để buildozer tự tải):
   ```
   buildozer android debug
   ```

3. Output: `bin/hosohanhchinh-5.0-debug.apk`

### Tính năng Android
- Camera capture để chụp giấy tờ → OCR
- Chọn file từ gallery (PNG/JPG/PDF)
- Multi-engine OCR (Tesseract nếu có, fallback Gemini)
- Trích xuất trường: CCCD, ngày sinh, họ tên, số thửa, tờ bản đồ, diện tích, số GCN
- Offline-first: OCR local, Gemini cloud tùy chọn

### Lưu ý
- Tesseract trên Android cần cài riêng (Termux) hoặc bundle trong APK
- Camera permission cần được cấp khi chạy app lần đầu
- APK ~30-50MB (không kèm model lớn)

## Model OCR nên dùng

### Cho Desktop (Windows)
| Engine | Ưu tiên | Offline | Ghi chú |
|---|---|---|---|
| Tesseract vie+eng | 1 | Có | Chuẩn dấu tiếng Việt, nhanh |
| RapidOCR ONNX | 2 | Có | Bắt số tốt hơn |
| Windows Native OCR | 3 | Có | Chỉ Win10/11 |
| Gemini Vision | 4 (fallback) | Không | Chỉ khi thiếu field critical |

### Cho Android
| Engine | Ưu tiên | Offline | Ghi chú |
|---|---|---|---|
| Tesseract vie (nếu có) | 1 | Có | Cần cài Termux |
| Gemini Vision | 2 | Không | Cloud, cần API key |
| (Tùy chọn) RapidOCR | 3 | Có | Nhẹ, chạy trên Android |

## Tiền xử lý theo loại giấy tờ

| Loại | Tiền xử lý | Engine |
|---|---|---|
| CCCD | MRZ decode + field extraction | Tesseract vie+eng |
| Sổ đỏ/GCN | Khử nền hoa văn + xoay A3 + tách đôi | Tesseract + RapidOCR |
| Đơn đề nghị | Form OCR (layout analysis) | Tesseract vie+eng |
| Hợp đồng | Multi-page + table extraction | Tesseract + Gemini fallback |
| Chữ viết tay | Tăng tương phản + psm 11 | Tesseract + Gemini |

## Hậu xử lý

1. Khôi phục dấu tiếng Việt (60+ regex)
2. Tách từ dính/ghép từ rách
3. Chuẩn hóa chữ-số (O/0, l/I/1)
4. ProtonX corrector (nếu có model)
5. Safety Guard validation
6. Provenance: nguồn + độ tin cậy + "cần đối chiếu"

## Lưu ý quan trọng

- Các claim về VietNamOCR Pro (>98.5%, 6-8s/trang) chưa được kiểm chứng độc lập
- ProtonX model dùng license v1.4-NC (non-commercial) — cần xác nhận quyền sử dụng
- Build EXE cần máy Windows; Build APK cần máy Linux với Android SDK
- App Android cần Tesseract cài riêng hoặc dùng Gemini cloud
