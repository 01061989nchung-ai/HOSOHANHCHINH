# buildozer.spec - Build HoSoHanhChinh v5.0 APK on Linux
# Yeu cau: buildozer, Android SDK, NDK, Python 3.10+

[app]
title = HoSoHanhChinh v5.0
package.name = hosohanhchinh
package.domain = org.vanvuthien
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json,txt
version = 5.0

requirements = python3,kivy,pillow,numpy,opencv,pyjnius,android

orientation = portrait
fullscreen = 0

# Android permissions
android.permissions = CAMERA,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,INTERNET

# Camera feature
android.features = android.hardware.camera,android.hardware.camera.autofocus

# API level
android.api = 33
android.minapi = 24
android.ndk = 25b
android.sdk = 33

# Bootstrap
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
