"""A zero-width `TracedPath` must leave no ink, like CE.

CE's `Camera.apply_stroke` returns immediately when `stroke_width == 0`; RTM's
TracedPath branch used to force `max(1, round(...))` and painted a 1 px trace.
The default-width case must keep drawing, so both directions are pinned here.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import pytest

try:
    import real_time_manim.vulkan_bind as vb
    from manim import ORIGIN, TracedPath
except Exception as exc:                      # pragma: no cover - import guard
    pytest.skip("manim/RTM unavailable: %s" % exc, allow_module_level=True)


class _Recorder:
    """Records DLL calls by name; answers 0 like the stub loader."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def _call(*args, **kwargs):
            self.calls.append(name)
            return 0
        return _call


def _emit(mob):
    """Send ``mob`` through the real dispatch with the DLL replaced by a spy."""
    renderer = vb.MLWindow(640, 360, hidden=True)
    recorder = _Recorder()
    real_dll = renderer.dll
    renderer.dll = recorder
    try:
        renderer._send(mob)
    finally:
        renderer.dll = real_dll
        renderer.close()
    return recorder.calls


def _trace(stroke_width=None):
    kwargs = {} if stroke_width is None else {"stroke_width": stroke_width}
    traced = TracedPath(lambda: ORIGIN, **kwargs)
    traced.set_points_as_corners([[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0]])
    return traced


def test_zero_width_traced_path_emits_no_ink():
    calls = _emit(_trace(stroke_width=0))
    ink = [name for name in calls
           if name in ("AddLineStrip", "AddBezierPath", "AddLine", "AddPolygon")]
    assert ink == [], "zero-width TracedPath drew %r" % (calls,)


def test_default_width_traced_path_still_draws():
    calls = _emit(_trace())
    assert "AddLineStrip" in calls, calls
