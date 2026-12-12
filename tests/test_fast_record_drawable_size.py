# -*- coding: utf-8 -*-
"""A visible window's drawable size is not the requested one -- and that is fine.

Report: `fast_record_scene(..., hidden=False)` wrote a **0-byte mp4** on a
tiling window manager.  The window asked for 1920x1080, the WM gave 1419x1713,
the pipe was told `-video_size 1920x1080`, every readback failed the size check,
the encoder never got a frame, and the file never opened (issue #164).

Cause: `enable_fast_record` used `win_w/win_h` -- the *requested* size -- for the
pipe, while the readback returns the *drawable* size.  `Vulkan_GetReadbackSize`
reports the requested size until the first present, so the mismatch is only
visible once the first frame is captured.

Fix: the pipe is re-opened at the drawable size with a `scale=` filter to the
requested output (what the live recorder already did).  A frame that arrives
after frames were already piped cannot resize `-video_size` mid-stream, so those
are dropped rather than sheared.

These tests pin the decision layer -- no window, no GPU, no ffmpeg.
"""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in __import__("sys").path:
    __import__("sys").path.insert(0, REPO)

# imported as a package module: `recording.py` uses relative imports
from real_time_manim.window import recording  # noqa: E402


class _Fake:
    """The slice of `RecordingMixin` the alignment decision touches."""

    def __init__(self, extent, fast=(1920, 1080), written=0, output=(1920, 1080)):
        self._extent = extent
        self._fast_w, self._fast_h = fast
        self._fast_frames_written = written
        self.output_w, self.output_h = output
        self._fast_record_pipe_mode = True
        self._fast_record_fps = 60
        self._fast_raw_buf = "stale"
        self.opened = []
        self.closed = 0

    # the two collaborators
    def _capture_extent(self):
        return self._extent

    def _open_fast_pipe(self, w, h, fps, video_filter=None):
        self.opened.append((w, h, fps, video_filter))
        self._fast_w, self._fast_h = w, h

    def _close_fast_pipe(self):
        self.closed += 1

    align = recording.RecordingMixin._align_fast_capture_size
    close = _close_fast_pipe


def test_matching_extent_does_not_touch_the_pipe():
    win = _Fake(extent=(1920, 1080))
    assert win.align() is True
    assert win.opened == [] and win.closed == 0


def test_a_resized_drawable_reopens_at_its_size_with_a_scale_filter():
    win = _Fake(extent=(1419, 1713))
    assert win.align() is True
    assert win.closed == 1
    assert win.opened == [(1419, 1713, 60,
                           "scale=1920:1080:flags=lanczos,setsar=1")]
    assert (win._fast_w, win._fast_h) == (1419, 1713)
    assert win._fast_raw_buf is None, "the buffer has to be reallocated"
    assert win._fast_frames_written == 0, "re-opening resets the counter"


def test_non_1080p_output_scales_to_the_requested_size():
    win = _Fake(extent=(1000, 1000), fast=(960, 540), output=(960, 540))
    win.align()
    assert win.opened[0][3] == "scale=960:540:flags=lanczos,setsar=1"


def test_mid_stream_resize_is_dropped_not_sheared():
    """`-video_size` cannot change once frames are in the pipe."""
    win = _Fake(extent=(1419, 1713), written=3)
    assert win.align() is False
    assert win.opened == [] and win.closed == 0


def test_bmp_segment_mode_is_not_reopened():
    win = _Fake(extent=(1419, 1713))
    win._fast_record_pipe_mode = False
    assert win.align() is True
    assert win.opened == [] and win.closed == 0
