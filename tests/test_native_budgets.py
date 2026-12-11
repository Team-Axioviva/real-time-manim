# -*- coding: utf-8 -*-
"""Native per-frame budgets must follow the surface size (RESOLUTION_PLAN S4).

The renderer has no 1920/1080 literal: every projection goes through ToNDC and
the swapchain extent is queried.  The *budgets* were constants, though, and
``PushVertex`` drops silently on overflow -- so at 2160p a dense Surface lost
the fills past the 1080p-sized cap.  ``native/rtm_budget.h`` derives the caps
from ``W*H`` while keeping the historical constants as the floor.

These tests drive the DLL headlessly (``RtmTest_*``; no window, GPU or image):

* 1080p still clips at exactly ``4 194 304`` vertices (the baseline budget did
  not move, which is what keeps 1080p output byte-identical);
* 2160p completes more vertices than that 1080p cap -- impossible if the budget
  were still constant, and the fill's last row reaches the bottom of the frame.

Run with::

    python -m pytest tests/test_native_budgets.py -q
"""

from __future__ import annotations

import ctypes
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_VERTICES_1080P = 4194304       # native/draw_common.h (the S4 floor)
MAX_VERTICES_2160P = 20736000      # derived: ceil(2.5 * 3840 * 2160)


def _dll_path():
    if sys.platform.startswith("win"):
        kinds = ("vulkan_core.dll",)
    elif sys.platform == "darwin":
        kinds = ("vulkan_core.dylib",)
    else:
        kinds = ("vulkan_core.so",)
    base = os.path.join(REPO, "real_time_manim")
    candidates = []
    for kind in kinds:
        candidates += [
            os.path.join(base, kind),
            os.path.join(REPO, "dist", "release", kind),
            os.path.join(REPO, "dist", "debug", kind),
        ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _load_dll():
    path = _dll_path()
    if path is None:
        pytest.skip("vulkan_core native library not built")
    try:
        dll = ctypes.CDLL(path)
    except OSError as exc:                              # pragma: no cover
        pytest.skip("vulkan_core cannot be loaded: %s" % exc)
    if not hasattr(dll, "RtmTest_SetSurfaceSize"):
        pytest.skip("the DLL predates the headless RtmTest_* probes")
    dll.RtmTest_SetSurfaceSize.restype = None
    dll.RtmTest_SetSurfaceSize.argtypes = [ctypes.c_uint, ctypes.c_uint]
    dll.RtmTest_ResetFrame.restype = None
    dll.RtmTest_ResetFrame.argtypes = []
    dll.RtmTest_VertexCount.restype = ctypes.c_uint
    dll.RtmTest_VertexCount.argtypes = []
    dll.RtmTest_ReadVertex.restype = ctypes.c_int
    dll.RtmTest_ReadVertex.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_float)]
    dll.BuildVerticesFromBezierPaths.restype = None
    dll.BuildVerticesFromBezierPaths.argtypes = []
    return dll


def _add_inset_quad(dll, w, h):
    """One filled quad covering the frame minus a half-pixel margin.

    The inset is what makes the cost 18 vertices per scanline (two partial edge
    pixels + one full-run quad) instead of a single 6-vertex span for an exactly
    aligned rectangle -- i.e. the same O(rows) shape a real Surface fill has.
    """
    x0, y0 = 0.5, 0.5
    x1, y1 = w - 0.5, h - 0.5
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    flat = []
    for i in range(4):
        a = corners[i]
        b = corners[(i + 1) % 4]
        flat.extend([a[0], a[1], 0.0,
                     a[0] + (b[0] - a[0]) / 3.0,
                     a[1] + (b[1] - a[1]) / 3.0, 0.0,
                     a[0] + 2.0 * (b[0] - a[0]) / 3.0,
                     a[1] + 2.0 * (b[1] - a[1]) / 3.0, 0.0,
                     b[0], b[1], 0.0])
    arr = (ctypes.c_float * len(flat))(*flat)
    dll.AddBezierPath(
        arr, ctypes.c_int(len(flat) // 3),
        ctypes.c_int(41), ctypes.c_int(53), ctypes.c_int(147), ctypes.c_float(0.5),
        ctypes.c_int(41), ctypes.c_int(53), ctypes.c_int(147), ctypes.c_float(1.0),
        ctypes.c_float(1.0), ctypes.c_int(0), ctypes.c_int(1), ctypes.c_float(1.0),
        ctypes.c_int(41), ctypes.c_int(53), ctypes.c_int(147),
        ctypes.c_float(0.0), ctypes.c_float(0.0),
        ctypes.c_float(0.0), ctypes.c_float(0.0))


def _tessellate(dll, w, h, quads):
    dll.RtmTest_SetSurfaceSize(ctypes.c_uint(w), ctypes.c_uint(h))
    dll.RtmTest_ResetFrame()
    for _ in range(quads):
        _add_inset_quad(dll, w, h)
    dll.BuildVerticesFromBezierPaths()
    return int(dll.RtmTest_VertexCount())


def test_1080p_budget_is_still_the_historical_constant():
    """The floor must not move: 1080p frames are baseline-gated byte-for-byte."""
    dll = _load_dll()
    # 300 quads x 1080 rows x 18 verts = 5.83 M, comfortably past the cap.
    count = _tessellate(dll, 1920, 1080, 300)
    assert count <= MAX_VERTICES_1080P, (
        "1080p emitted %d vertices, above the historical cap %d: the S4 floor "
        "was raised, so 1080p output can no longer be byte-identical"
        % (count, MAX_VERTICES_1080P))
    assert count >= MAX_VERTICES_1080P - 6, (
        "1080p stopped at %d vertices, well short of the historical cap %d: the "
        "budget shrank" % (count, MAX_VERTICES_1080P))


def test_2160p_budget_scales_and_completes_the_fill():
    """The 4x fill area must fit: the cap is derived from W*H, not constant."""
    dll = _load_dll()
    # 120 quads x 2160 rows x 18 verts = 4.67 M > the old 1080p cap, and well
    # inside the derived 2160p cap (20.74 M).
    count = _tessellate(dll, 3840, 2160, 120)

    assert count > MAX_VERTICES_1080P, (
        "2160p stopped at %d vertices, the 1080p cap %d: fills are still being "
        "dropped at 4x the area" % (count, MAX_VERTICES_1080P))
    assert count < MAX_VERTICES_2160P, (
        "2160p emitted %d vertices, at/above the derived cap %d: the test needs "
        "a smaller workload or the budget is too small" % (count, MAX_VERTICES_2160P))

    # The final quad must have reached the bottom scanline; a mid-fill cap hit
    # truncates the last rows of that quad.
    out = (ctypes.c_float * 6)()
    max_y = 0.0
    for i in range(count - 1, count - 7, -1):        # the last row's 6 vertices
        assert dll.RtmTest_ReadVertex(ctypes.c_int(i), out)
        py = (out[1] + 1.0) * 0.5 * 2160.0
        if py > max_y:
            max_y = py
    assert max_y >= 2158.0, (
        "the last quad's fill stopped at y=%.1f of 2160: the vertex budget was "
        "exhausted mid-fill" % max_y)
