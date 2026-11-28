# -*- coding: utf-8 -*-
"""
HoSoHanhChinh v5.0 - Android App with Camera OCR
Kivy-based Android application for administrative procedures with OCR.

Features:
- Camera capture for document input
- Multi-engine OCR (Tesseract + RapidOCR + Gemini)
- Vietnamese diacritic restoration
- Field extraction for CCCD, GCN, Don, Hop dong
- Offline-first with optional Gemini cloud fallback
"""

import os
import sys
import re
import json
import hashlib
import tempfile
import threading
import time
from datetime import datetime

# Kivy imports
try:
    from kivy.app import App
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.image import Image
    from kivy.uix.textinput import TextInput
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.popup import Popup
    from kivy.uix.filechooser import FileChooserListView
    from kivy.uix.camera import Camera
    from kivy.clock import Clock
    from kivy.graphics.texture import Texture
    from kivy.core.window import Window
    from kivy.utils import platform
    KIVY_AVAILABLE = True
except ImportError:
    KIVY_AVAILABLE = False
    print("Kivy not available. Install with: pip install kivy")

# Android-specific imports
try:
    from android.permissions import request_permissions, Permission
    from android.storage import primary_external_storage_path
    ANDROID_AVAILABLE = True
except ImportError:
    ANDROID_AVAILABLE = False

# OCR imports (conditional)
try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

try:
    from PIL import Image as PILImage
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# Import v5 OCR improvements
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from ocr_v5_improvements import (
        _deskew_image_v5, _cached_ocr_result, _clear_ocr_cache,
        validate_ocr_safety_guard, correct_vietnamese_text_protonx,
        restore_vietnamese_diacritics_v5, ocr_image_v5,
    )
    OCR_V5_AVAILABLE = True
except Exception:
    OCR_V5_AVAILABLE = False


class OCRProcessor:
    """OCR processing engine for Android."""
    
    def __init__(self):
        self.tesseract_cmd = self._find_tesseract()
        self.has_vie = self._check_vie_lang()
    
    def _find_tesseract(self):
        """Find Tesseract binary."""
        import shutil
        cmd = shutil.which("tesseract")
        if cmd:
            return cmd
        # Android paths
        for p in ["/data/data/org.vanvuthien.hosohanhchinh/files/tesseract",
                  "/system/bin/tesseract"]:
            if os.path.isfile(p):
                return p
        return None
    
    def _check_vie_lang(self):
        """Check if Vietnamese language pack is available."""
        if not self.tesseract_cmd:
            return False
        try:
            import subprocess
            out = subprocess.check_output(
                [self.tesseract_cmd, "--list-langs"],
                text=True, stderr=subprocess.STDOUT, timeout=5
            )
            return "vie" in out.lower()
        except Exception:
            return False
    
    def ocr_image(self, img_path, lang="vie+eng"):
        """Run OCR on an image file."""
        if not self.tesseract_cmd:
            return "[Tesseract not available]"
        try:
            import subprocess
            res = subprocess.run(
                [self.tesseract_cmd, img_path, "stdout", "-l", lang, "--dpi", "300", "--psm", "6"],
                capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=30
            )
            text = res.stdout.strip() if res.returncode == 0 else ""
            if OCR_V5_AVAILABLE:
                text = restore_vietnamese_diacritics_v5(text)
            return text
        except Exception as e:
            return f"[OCR Error: {e}]"
    
    def ocr_camera_frame(self, frame_array):
        """OCR a camera frame (numpy array)."""
        if not PIL_AVAILABLE:
            return "[PIL not available]"
        try:
            from PIL import Image
            import numpy as np
            img = Image.fromarray(frame_array)
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                img.save(tf.name)
                path = tf.name
            text = self.ocr_image(path)
            os.remove(path)
            return text
        except Exception as e:
            return f"[Camera OCR Error: {e}]"
    
    def extract_fields(self, text):
        """Extract common fields from OCR text."""
        fields = {}
        # CCCD 12 số
        cccd_match = re.search(r"\b0\d{11}\b", text)
        if cccd_match:
            fields["cccd"] = cccd_match.group(0)
        # Ngày sinh (dd/mm/yyyy)
        date_match = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
        if date_match:
            fields["ngay"] = date_match.group(0)
        # Họ tên (sau "Họ và tên:" hoặc "Ông:" / "Bà:")
        name_match = re.search(r"(?:Họ và tên|Ông|Bà)\s*[:：]\s*([A-ZÀ-ỹ\s]+?)(?:\n|$)", text, re.IGNORECASE)
        if name_match:
            fields["ho_ten"] = name_match.group(1).strip()
        # Số thửa đất
        thua_match = re.search(r"(?:Thửa|thua)\s*(?:đất|dat)\s*(?:số|so)?\s*:?\s*(\d{1,4})", text, re.IGNORECASE)
        if thua_match:
            fields["so_thua"] = thua_match.group(1)
        # Tờ bản đồ
        to_match = re.search(r"(?:Tờ|to)\s*(?:bản đồ|ban do)\s*(?:số|so)?\s*:?\s*(\d{1,4})", text, re.IGNORECASE)
        if to_match:
            fields["so_to_ban_do"] = to_match.group(1)
        # Diện tích
        dt_match = re.search(r"(?:Diện tích|Dien tich)\s*:?\s*(\d+[.,]\d+)\s*m", text, re.IGNORECASE)
        if dt_match:
            fields["dien_tich"] = dt_match.group(1)
        # Số GCN
        gcn_match = re.search(r"\b[A-Z]{2}\s*\d{6,8}\b", text)
        if gcn_match:
            fields["so_gcn"] = gcn_match.group(0)
        return fields


class CameraOCRWidget(BoxLayout):
    """Widget for camera capture and OCR."""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.ocr = OCRProcessor()
        self.captured_text = ""
        self.captured_fields = {}
        
        # Camera
        self.camera = Camera(resolution=(1280, 720), play=True)
        self.add_widget(self.camera)
        
        # Buttons
        btn_layout = BoxLayout(size_hint_y=0.15)
        self.capture_btn = Button(text="Chụp & OCR", size_hint_x=0.5)
        self.capture_btn.bind(on_press=self.capture_and_ocr)
        btn_layout.add_widget(self.capture_btn)
        
        self.file_btn = Button(text="Chọn file", size_hint_x=0.5)
        self.file_btn.bind(on_press=self.choose_file)
        btn_layout.add_widget(self.file_btn)
        self.add_widget(btn_layout)
        
        # Result area
        self.result_label = Label(text="Kết quả OCR sẽ hiển thị ở đây", 
                                  size_hint_y=0.3, text_size=(Window.width, None))
        scroll = ScrollView(size_hint_y=0.3)
        scroll.add_widget(self.result_label)
        self.add_widget(scroll)
    
    def capture_and_ocr(self, instance):
        """Capture camera frame and run OCR."""
        try:
            texture = self.camera.texture
            if texture:
                # Get pixel data
                pixels = texture.pixels
                size = texture.size
                # Convert to PIL Image
                if PIL_AVAILABLE:
                    from PIL import Image
                    img = Image.frombytes('RGBA', size, pixels)
                    img = img.convert('RGB')
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                        img.save(tf.name)
                        path = tf.name
                    # Run OCR in background
                    threading.Thread(target=self._run_ocr, args=(path,)).start()
        except Exception as e:
            self.result_label.text = f"Lỗi chụp: {e}"
    
    def _run_ocr(self, img_path):
        """Run OCR in background thread."""
        try:
            text = self.ocr.ocr_image(img_path)
            fields = self.ocr.extract_fields(text)
            self.captured_text = text
            self.captured_fields = fields
            
            # Update UI on main thread
            result = f"=== KẾT QUẢ OCR ===\n{text}\n\n=== TRƯỜNG TRÍCH XUẤT ===\n"
            for k, v in fields.items():
                result += f"  {k}: {v}\n"
            Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', result))
        except Exception as e:
            Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', f"Lỗi: {e}"))
        finally:
            try:
                os.remove(img_path)
            except Exception:
                pass
    
    def choose_file(self, instance):
        """Open file chooser."""
        content = BoxLayout(orientation="vertical")
        fc = FileChooserListView(filters=["*.png", "*.jpg", "*.jpeg", "*.pdf"])
        content.add_widget(fc)
        
        btn = Button(text="Chọn", size_hint_y=0.1)
        popup = Popup(title="Chọn file", content=content, size_hint=(0.9, 0.9))
        
        def on_select(btn):
            if fc.selection:
                path = fc.selection[0]
                threading.Thread(target=self._run_ocr, args=(path,)).start()
            popup.dismiss()
        
        btn.bind(on_press=on_select)
        content.add_widget(btn)
        popup.open()


class HoSoHanhChinhApp(App):
    """Main Android application."""
    
    def build(self):
        # Request permissions on Android
        if ANDROID_AVAILABLE:
            try:
                request_permissions([
                    Permission.CAMERA,
                    Permission.READ_EXTERNAL_STORAGE,
                    Permission.WRITE_EXTERNAL_STORAGE,
                ])
            except Exception:
                pass
        
        layout = BoxLayout(orientation="vertical")
        
        # Title
        title = Label(text="HoSoHanhChinh v5.0 - OCR", size_hint_y=0.08, font_size=20)
        layout.add_widget(title)
        
        # Camera OCR widget
        self.camera_widget = CameraOCRWidget()
        layout.add_widget(self.camera_widget)
        
        return layout
    
    def on_pause(self):
        return True
    
    def on_resume(self):
        pass


def main():
    if KIVY_AVAILABLE:
        HoSoHanhChinhApp().run()
    else:
        print("Kivy not available. Running in CLI mode.")
        # CLI fallback for testing
        ocr = OCRProcessor()
        if len(sys.argv) > 1:
            path = sys.argv[1]
            text = ocr.ocr_image(path)
            fields = ocr.extract_fields(text)
            print("=== OCR RESULT ===")
            print(text)
            print("\n=== FIELDS ===")
            for k, v in fields.items():
                print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
