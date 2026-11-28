# HoSoHanhChinh v5.0 — Android APK Build via GitHub Actions

## Cách build APK trên GitHub

### Bước 1: Tạo repository trên GitHub
1. Tạo repo mới trên GitHub (public hoặc private)
2. Upload toàn bộ thư mục `v5.0/` vào repo

### Bước 2: Trigger build
1. Vào tab **Actions** trên GitHub repo
2. Chọn workflow **Build HoSoHanhChinh v5.0 APK**
3. Nhấn **Run workflow** → **Run workflow**
4. Chờ ~30-60 phút để build hoàn thành

### Bước 3: Tải APK
1. Sau khi build xong, vào **Actions** → click vào run mới nhất
2. Scroll xuống phần **Artifacts**
3. Tải file `hosohanhchinh-v5.0-apk.zip`
4. Giải nén → file `.apk`

### Cài APK trên điện thoại Android
1. Bật **Cài đặt → Bảo mật → Nguồn không xác định** (Allow unknown sources)
2. Mở file `.apk` trên điện thoại
3. Cấp quyền Camera, Storage khi được hỏi

## Cấu trúc repo

```
├── main.py                          # Entry point (Kivy)
├── hosohanhchinh_android.py          # Android app (camera + OCR)
├── ocr_v5_improvements.py           # OCR v5.0 improvements
├── buildozer.spec                   # Buildozer config
├── .github/
│   └── workflows/
│       └── build-apk.yml            # GitHub Actions workflow
└── (optional) models/              # ProtonX/ONNX models
```

## Tính năng APK
- 📷 Camera capture → OCR trực tiếp
- 📁 Chọn file từ gallery
- 🔤 Multi-engine OCR (Tesseract + Gemini)
- 📋 Trích xuất: CCCD, ngày sinh, họ tên, số thửa, tờ bản đồ, diện tích, số GCN
- 🔒 Offline-first, Gemini cloud tùy chọn

## Lưu ý
- Build mất ~30-60 phút trên GitHub Actions (free tier)
- APK ~30-50MB (không kèm model lớn)
- Tesseract cần cài riêng trên Android (Termux) hoặc dùng Gemini cloud
- Nếu build fail, kiểm tra log trong Actions tab
