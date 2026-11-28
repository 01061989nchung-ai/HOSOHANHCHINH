# -*- coding: utf-8 -*-
"""
HoSoHanhChinh v5.0 - Android App
Main entry point for Buildozer/Kivy.
"""

import os
import sys

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the main app
from hosohanhchinh_android import HoSoHanhChinhApp

if __name__ == "__main__":
    HoSoHanhChinhApp().run()
