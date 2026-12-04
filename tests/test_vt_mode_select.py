"""The macOS zero-copy recorder is opt-in and macOS-only.

The path itself needs a Mac (Metal + VideoToolbox), but the selection rule is
pure Python and must never change what the default recorder does.
"""
import sys

import pytest

from real_time_manim.window.recording import RecordingMixin


def _window():
    win = RecordingMixin.__new__(RecordingMixin)
    win.dll = None
    win._fast_record_path = "out.mp4"
    return win


def test_off_without_the_env(monkeypatch):
    monkeypatch.delenv("RTM_MAC_VT", raising=False)
    assert _window()._start_vt_record(1920, 1080, 60) is False


@pytest.mark.skipif(sys.platform == "darwin",
                    reason="on macOS this would try to load the native export")
def test_env_alone_does_not_enable_it_off_macos(monkeypatch):
    monkeypatch.setenv("RTM_MAC_VT", "1")
    assert _window()._start_vt_record(1920, 1080, 60) is False


def test_missing_native_export_falls_back(monkeypatch, capsys):
    monkeypatch.setenv("RTM_MAC_VT", "1")
    monkeypatch.setattr(sys, "platform", "darwin")
    assert _window()._start_vt_record(1920, 1080, 60) is False
    assert "Vulkan_VTStart" in capsys.readouterr().out


class _Capture:
    """Stand-in for a ctypes function: settable restype/argtypes, callable."""

    def __init__(self, ok):
        self.ok = ok
        self.restype = None
        self.argtypes = None
        self.seen = []

    def __call__(self, index):
        self.seen.append(index)
        return 1 if self.ok else 0


class _Dll:
    def __init__(self, capture):
        self.Vulkan_VTCapture = capture


def _vt_window(capture):
    win = RecordingMixin.__new__(RecordingMixin)
    win.dll = _Dll(capture)
    win._vt_mode = True
    win._fast_record_frame_idx = 7
    return win


def test_capture_uses_the_frame_index():
    capture = _Capture(ok=True)
    assert _vt_window(capture)._capture_fast_frame() is None
    assert capture.seen == [7]


def test_capture_failure_names_the_frame():
    win = _vt_window(_Capture(ok=False))
    with pytest.raises(RuntimeError, match="frame 7"):
        win._capture_fast_frame()
