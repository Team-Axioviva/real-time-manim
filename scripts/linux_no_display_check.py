"""A machine without a display must fail with an explanation, not a blank frame.

Run with DISPLAY unset; exits 0 only when the message names the missing X11
display.
"""
from __future__ import annotations

import sys

from real_time_manim.vulkan_bind import MLWindow

try:
    MLWindow(1920, 1080)
except RuntimeError as exc:
    print(exc)
    sys.exit(0 if "no X11 display" in str(exc) else 1)

print("error: MLWindow() succeeded without a display")
sys.exit(1)
