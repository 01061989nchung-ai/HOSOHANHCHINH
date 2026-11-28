# build_exe.bat - Build HoSoHanhChinh v5.0 EXE on Windows
# Yeu cau: Python 3.10+, pip install -r requirements.txt, pip install pyinstaller

@echo off
chcp 65001 >nul
echo === Build HoSoHanhChinh v5.0 EXE ===

REM Cai dependencies
pip install -r requirements.txt
pip install pyinstaller

REM Build EXE
pyinstaller --noconsole --onefile --name "HoSoHanhChinh_v5.0" ^
    --add-data "config_thutuc.json;." ^
    --add-data "models;models" ^
    --add-data "ocr_v5_improvements.py;." ^
    --hidden-import "rapidocr_onnxruntime" ^
    --hidden-import "pypdfium2" ^
    --hidden-import "fitz" ^
    --hidden-import "docx" ^
    --hidden-import "PIL" ^
    --hidden-import "numpy" ^
    --hidden-import "cv2" ^
    --hidden-import "ctranslate2" ^
    --hidden-import "onnxruntime" ^
    kiem_tra_ho_so_app_v5.0.py

echo === Build complete ===
echo Output: dist\HoSoHanhChinh_v5.0.exe
pause
