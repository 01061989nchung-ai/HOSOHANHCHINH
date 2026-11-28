[app]
title = HoSoHanhChinh v5.0
package.name = hosohanhchinh
package.domain = org.vanvuthien
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json,txt
version = 5.0

requirements = python3,kivy,pyjnius

orientation = portrait
fullscreen = 0

android.permissions = CAMERA,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,INTERNET
# NOTE: android.features is not supported by python-for-android's apk
# command yet (buildozer would pass an unrecognized "--feature" flag),
# so it must stay disabled here.

android.api = 33
android.minapi = 24
android.ndk = 25b

p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
