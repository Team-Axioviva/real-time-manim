# -*- coding: utf-8 -*-
"""The output-format contract: two axes, one decision point, no rewriting.

The renderer used to support exactly 1920x1080@60 and silently rewrote every
other request (``MLWindow`` printed "forcing 1920x1080", the live pipe scaled
to it, the encoder was told 1920x1080).  The fix introduces
``real_time_manim.output_format`` and threads ``(w, h, fps)`` through the
window, ``FrameServer``, the record helpers, the split workers and the ffmpeg
arguments.

Everything here is headless: the format decisions are pure, and the two
GPU-touching layers are replaced by the same kind of stub the rest of the suite
uses.  The one thing this file deliberately does *not* do is render -- the
byte-identical 1080p60 gate lives in ``test_output_baselines.py``.
"""
import contextlib
import json
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from real_time_manim.output_format import (  # noqa: E402
    MAX_AREA,
    MAX_SIDE,
    MIN_SIDE,
    OutputFormatError,
    TESTED_FPS,
    TESTED_SIZES,
    check_format,
    frame_width_for,
    fps_warning,
    parse_size,
    resolve_format,
    size_warning,
)


@pytest.fixture(autouse=True)
def _clean_output_env(monkeypatch):
    """An exported RTM_RESOLUTION/RTM_FPS must not steer these expectations."""
    monkeypatch.delenv("RTM_RESOLUTION", raising=False)
    monkeypatch.delenv("RTM_FPS", raising=False)


# ---------------------------------------------------------------------------
# the constants are the published contract
# ---------------------------------------------------------------------------

def test_the_published_limits_and_matrices_are_pinned():
    assert (MIN_SIDE, MAX_SIDE, MAX_AREA) == (320, 7680, 33_200_000)
    assert TESTED_SIZES == {
        (1920, 1080), (1280, 720), (2560, 1440), (3840, 2160),
        (1280, 960), (1080, 1080), (1080, 1920),
    }
    assert TESTED_FPS == {24, 25, 30, 50, 60, 120}


# ---------------------------------------------------------------------------
# accepted / rejected sizes
# ---------------------------------------------------------------------------

def test_every_tested_size_is_accepted_without_a_warning():
    for w, h in TESTED_SIZES:
        got_w, got_h, got_fps, warnings = check_format(w, h, 60)
        assert (got_w, got_h, got_fps) == (w, h, 60)
        assert warnings == [], (w, h, warnings)


def test_every_tested_rate_is_accepted_without_a_warning():
    for fps in TESTED_FPS:
        assert check_format(1920, 1080, fps)[3] == []


def test_an_odd_side_names_the_yuv420p_rule():
    for w, h in ((1919, 1080), (1920, 1081)):
        with pytest.raises(OutputFormatError, match="even"):
            check_format(w, h, 60)


def test_the_minimum_side_is_320_and_below_is_rejected():
    assert check_format(320, 320, 60)[:3] == (320, 320, 60)
    # 318/319 are both below the minimum; the odd one is rejected by the
    # even-size rule first, so only the even neighbour can name MIN_SIDE.
    with pytest.raises(OutputFormatError, match="MIN_SIDE"):
        check_format(318, 720, 60)
    with pytest.raises(OutputFormatError):
        check_format(319, 720, 60)
    with pytest.raises(OutputFormatError):
        check_format(321, 720, 60)
    assert check_format(322, 720, 60)[:3] == (322, 720, 60)


def test_the_maximum_side_is_7680_and_above_is_rejected():
    assert check_format(7680, 4320, 60)[:3] == (7680, 4320, 60)
    with pytest.raises(OutputFormatError):
        check_format(7681, 4320, 60)       # odd, rejected before MAX_SIDE
    with pytest.raises(OutputFormatError, match="MAX_SIDE"):
        check_format(7682, 4320, 60)


def test_the_area_ceiling_names_max_area():
    # 7680 * 4324 = 33_208_320 > MAX_AREA, while each side is still <= MAX_SIDE
    # and even -- so the area rule is the only one that can reject it.
    with pytest.raises(OutputFormatError, match="MAX_AREA"):
        check_format(7680, 4324, 60)


# ---------------------------------------------------------------------------
# accepted / rejected frame rates
# ---------------------------------------------------------------------------

def test_fps_must_be_an_integer():
    for value in (23.5, "60", None):
        with pytest.raises(OutputFormatError, match="integer"):
            check_format(320, 320, value)


def test_fps_bounds_are_one_and_240():
    assert check_format(320, 320, 1)[2] == 1
    assert check_format(320, 320, 240)[2] == 240
    with pytest.raises(OutputFormatError, match="below 1"):
        check_format(320, 320, 0)
    with pytest.raises(OutputFormatError, match="above 240"):
        check_format(320, 320, 241)


# ---------------------------------------------------------------------------
# untested-but-legal combinations warn, never raise
# ---------------------------------------------------------------------------

def test_an_untested_size_warns_once_and_is_still_honoured():
    w, h, fps, warnings = check_format(1600, 900, 60)
    assert (w, h, fps) == (1600, 900, 60)
    assert warnings == [size_warning(1600, 900)]


def test_an_untested_rate_warns_once_and_is_still_honoured():
    w, h, fps, warnings = check_format(1920, 1080, 29)
    assert (w, h, fps) == (1920, 1080, 29)
    assert warnings == [fps_warning(29)]


def test_two_untested_axes_emit_two_lines():
    *_, warnings = check_format(1600, 900, 29)
    assert len(warnings) == 2
    assert any("1600x900" in line for line in warnings)
    assert any("29 fps" in line for line in warnings)


# ---------------------------------------------------------------------------
# environment defaults and precedence
# ---------------------------------------------------------------------------

def test_resolve_defaults_to_1920x1080_at_60():
    assert resolve_format()[:3] == (1920, 1080, 60)


def test_environment_supplies_only_what_the_caller_omits(monkeypatch):
    monkeypatch.setenv("RTM_RESOLUTION", "1280x720")
    monkeypatch.setenv("RTM_FPS", "30")
    assert resolve_format()[:3] == (1280, 720, 30)
    # Explicit arguments beat the environment on each axis independently.
    assert resolve_format(fps=25)[:3] == (1280, 720, 25)
    assert resolve_format(width=1920, height=1080)[:3] == (1920, 1080, 30)


def test_a_malformed_environment_names_the_variable(monkeypatch):
    monkeypatch.setenv("RTM_RESOLUTION", "720p")
    with pytest.raises(OutputFormatError, match="RTM_RESOLUTION"):
        resolve_format()
    monkeypatch.setenv("RTM_RESOLUTION", "1280x720")
    monkeypatch.setenv("RTM_FPS", "thirty")
    with pytest.raises(OutputFormatError, match="RTM_FPS"):
        resolve_format()


def test_parse_size_accepts_the_forms_a_user_types():
    assert parse_size("1280x720") == (1280, 720)
    assert parse_size("1280X720") == (1280, 720)
    assert parse_size("1280*720") == (1280, 720)
    with pytest.raises(OutputFormatError, match="WxH"):
        parse_size("720p")


# ---------------------------------------------------------------------------
# frame_width derivation (what `MLWindow` applies to manim's config)
# ---------------------------------------------------------------------------

def test_frame_width_follows_the_pixel_aspect():
    assert frame_width_for(1920, 1080) == pytest.approx(14.222222222222221)
    assert frame_width_for(1280, 960) == pytest.approx(8.0 * 4 / 3)
    assert frame_width_for(1080, 1080) == pytest.approx(8.0)
    assert frame_width_for(1080, 1920) == pytest.approx(4.5)
    # 16:9 sizes keep the historical 14.222 x 8 frame exactly, which is what
    # keeps every 1080p baseline byte-identical.
    assert frame_width_for(1920, 1080) == 8.0 * (1920 / 1080)


def test_apply_frame_config_sets_and_restores_manim(monkeypatch):
    from manim import config
    from real_time_manim.output_format import apply_frame_config, restore_frame_config

    before = (config.frame_width, config.pixel_width, config.pixel_height)
    try:
        previous = apply_frame_config(1280, 960)
        assert config.frame_width == pytest.approx(
            config.frame_height * 1280 / 960)
        assert (config.pixel_width, config.pixel_height) == (1280, 960)
        restore_frame_config(previous)
        assert (config.frame_width, config.pixel_width,
                config.pixel_height) == before
    finally:
        config.frame_width, config.pixel_width, config.pixel_height = before


# ---------------------------------------------------------------------------
# MLWindow's precedence (pure; no DLL)
# ---------------------------------------------------------------------------

def test_window_format_precedence_and_override():
    from real_time_manim.window.core import resolve_window_format

    assert resolve_window_format(1280, 720, 30)[:3] == (1280, 720, 30)
    # A recording context pins the size and rate over the scene's request.
    assert resolve_window_format(1920, 1080, 60,
                                 (1280, 720, 30))[:3] == (1280, 720, 30)
    # ``None`` on an axis leaves the explicit/other value alone.
    assert resolve_window_format(640, 480, 60,
                                 (1280, 720, None))[:3] == (1280, 720, 60)


# ---------------------------------------------------------------------------
# FrameServer owns the format it will hand back
# ---------------------------------------------------------------------------

def test_frame_server_pins_the_format_for_the_scene_window(monkeypatch):
    import real_time_manim.frames as frames
    from real_time_manim.window import MLWindow

    seen = {}

    class _Timeline:
        finish_hooks = False

        def frame_times(self, fps):
            return [0.0] * int(fps)

    class _Dll:
        def Vulkan_GetReadbackSize(self, width, height):
            return 0                       # fall back to win_w/win_h

    class _Window:
        def __init__(self):
            self.win_w, self.win_h, self.fps = MLWindow._format_override
            self._cursor = 1.0
            self._defer_close = False
            self.dll = _Dll()

        def build_timeline(self):
            return _Timeline()

        def close(self):
            pass

    def fake_lifecycle(scene):
        seen["override"] = MLWindow._format_override
        frames._LAST_WINDOWS.append(_Window())

    monkeypatch.setattr("real_time_manim.record.scene_lifecycle",
                        fake_lifecycle)
    monkeypatch.setattr(frames.FrameServer, "_bind_raw_readback",
                        lambda self: setattr(self, "_raw_bgra", None))

    server = frames.FrameServer(object, width=1280, height=720, fps=30)
    try:
        assert seen["override"] == (1280, 720, 30)
        assert server.fps == 30
        assert server.frame_size == (1280, 720)
        assert server.frame_times(30) == [0.0] * 30
        # The pin is restored when the scene has finished constructing.
        assert MLWindow._format_override is None
    finally:
        server.close()


# ---------------------------------------------------------------------------
# record helpers pass the resolved trio to the recorder
# ---------------------------------------------------------------------------

class _FakeWindow:
    def __init__(self, calls):
        self.calls = calls

    def start_record(self, out, **kwargs):
        self.calls["start"] = (out, kwargs)

    def stop_record(self):
        self.calls["stop"] = True

    def enable_fast_record(self, out, **kwargs):
        self.calls["enable"] = (out, kwargs)

    def _finish_fast_record(self):
        self.calls["finish"] = True


def test_record_scene_forwards_the_resolved_format(monkeypatch):
    import real_time_manim.record as record
    from real_time_manim.window import MLWindow

    calls = {}
    captured = {}

    def fake_run(scene, out_path, on_init, on_close, *a, **k):
        captured["override"] = MLWindow._format_override
        win = _FakeWindow(calls)
        on_init(win, out_path)
        on_close(win)
        return {"out_path": out_path, "windows": [out_path], "files": []}

    monkeypatch.setattr(record, "_run", fake_run)
    monkeypatch.setattr("real_time_manim.window.recording.resolve_encoder",
                        lambda *a, **k: {})
    monkeypatch.setattr(record, "scene_prepared",
                        lambda scene: contextlib.nullcontext())
    monkeypatch.setattr(record, "_device_selection",
                        lambda device: contextlib.nullcontext())

    record.record_scene(object, "/tmp/x.mp4", width=1280, height=720, fps=30)
    assert captured["override"] == (1280, 720, 30)
    assert calls["start"][1]["fps"] == 30
    assert MLWindow._format_override is None


def test_fast_record_scene_forwards_the_resolved_format(monkeypatch):
    import real_time_manim.record as record
    from real_time_manim.window import MLWindow

    calls = {}
    captured = {}

    def fake_plan(*a, **k):
        captured["plan"] = k
        return None

    def fake_run(scene, out_path, on_init, on_close, *a, **k):
        captured["override"] = MLWindow._format_override
        win = _FakeWindow(calls)
        on_init(win, out_path)
        on_close(win)
        return {"out_path": out_path, "windows": [out_path], "files": []}

    monkeypatch.setattr(record, "_run", fake_run)
    monkeypatch.setattr(record, "_parallel_plan", fake_plan)
    monkeypatch.setattr("real_time_manim.window.recording.resolve_encoder",
                        lambda *a, **k: {})
    monkeypatch.setattr(record, "scene_prepared",
                        lambda scene: contextlib.nullcontext())
    monkeypatch.setattr(record, "_device_selection",
                        lambda device: contextlib.nullcontext())

    record.fast_record_scene(object, "/tmp/x.mp4", width=1280, height=720,
                             fps=30)
    assert captured["plan"]["width"] == 1280
    assert captured["plan"]["height"] == 720
    assert captured["override"] == (1280, 720, 30)
    assert calls["enable"][1]["fps"] == 30
    assert MLWindow._format_override is None


# ---------------------------------------------------------------------------
# the encoder is told the real size and rate
# ---------------------------------------------------------------------------

def _value(argv, flag):
    return argv[argv.index(flag) + 1]


def test_the_pipe_argv_carries_the_real_video_size_and_rate():
    from real_time_manim.window.recording import fast_pipe_ffmpeg_args

    argv = fast_pipe_ffmpeg_args(1280, 720, 30, "bgra", "out.mp4")
    assert _value(argv, "-video_size") == "1280x720"
    assert _value(argv, "-framerate") == "30"

    default = fast_pipe_ffmpeg_args(1920, 1080, 60, "bgra", "out.mp4")
    assert _value(default, "-video_size") == "1920x1080"
    assert _value(default, "-framerate") == "60"


def test_the_worker_segment_argv_matches_the_single_pass_argv():
    from real_time_manim._record_worker import segment_ffmpeg
    from real_time_manim.window.recording import fast_pipe_ffmpeg_args

    live = fast_pipe_ffmpeg_args(1280, 720, 30, "bgra", "a.mp4")
    worker = segment_ffmpeg(1280, 720, 30, "bgra", "a.mp4")
    assert live == worker


# ---------------------------------------------------------------------------
# worker process: argv -> recorder -> segment sidecar
# ---------------------------------------------------------------------------

def test_worker_forwards_width_height_and_fps_and_records_the_format(
        tmp_path, monkeypatch):
    import real_time_manim._record_worker as worker
    import real_time_manim.record as record

    calls = {}

    def fake_record(scene_cls, out_path, **kwargs):
        calls["out_path"] = out_path
        calls["kwargs"] = kwargs
        with open(out_path, "wb") as fh:
            fh.write(b"segment")
        return {"files": [out_path]}

    media_dir = tmp_path / "media"
    monkeypatch.setattr(worker, "resolve_scene", lambda *a: object)
    monkeypatch.setattr(record, "fast_record_scene", fake_record)
    monkeypatch.setattr(worker, "_private_media_dir", lambda p: str(media_dir))
    monkeypatch.setattr(worker, "_dump_sounds", lambda p: None)
    monkeypatch.setattr(worker, "_dump_subcaptions", lambda p: None)

    out = str(tmp_path / "seg_000.mp4")
    had = os.environ.pop("RTM_IN_WORKER", None)
    try:
        code = worker.main(["module", "m", "Scene", "0", "2", "10", out,
                            "30", "1280", "720", "0.0"])
    finally:
        os.environ.pop("RTM_IN_WORKER", None)
        if had is not None:
            os.environ["RTM_IN_WORKER"] = had

    assert code == 0
    assert calls["kwargs"]["fps"] == 30
    assert calls["kwargs"]["width"] == 1280
    assert calls["kwargs"]["height"] == 720
    assert calls["kwargs"]["segment"] == (0, 5)      # frame_block(10, 2, 0)
    with open(out + ".format.json", encoding="utf-8") as fh:
        assert json.load(fh) == {"width": 1280, "height": 720, "fps": 30}


def test_worker_without_a_size_keeps_the_old_argv_shape(tmp_path, monkeypatch):
    import real_time_manim._record_worker as worker
    import real_time_manim.record as record

    calls = {}

    def fake_record(scene_cls, out_path, **kwargs):
        calls["kwargs"] = kwargs
        with open(out_path, "wb") as fh:
            fh.write(b"segment")
        return {"files": [out_path]}

    monkeypatch.setattr(worker, "resolve_scene", lambda *a: object)
    monkeypatch.setattr(record, "fast_record_scene", fake_record)
    monkeypatch.setattr(worker, "_private_media_dir",
                        lambda p: str(tmp_path / "m"))
    monkeypatch.setattr(worker, "_dump_sounds", lambda p: None)
    monkeypatch.setattr(worker, "_dump_subcaptions", lambda p: None)

    out = str(tmp_path / "seg_000.mp4")
    had = os.environ.pop("RTM_IN_WORKER", None)
    try:
        code = worker.main(["module", "m", "Scene", "0", "1", "1", out,
                            "60", "0.0"])
    finally:
        os.environ.pop("RTM_IN_WORKER", None)
        if had is not None:
            os.environ["RTM_IN_WORKER"] = had

    assert code == 0
    assert calls["kwargs"]["fps"] == 60
    assert "width" not in calls["kwargs"]
    assert not os.path.exists(out + ".format.json")


# ---------------------------------------------------------------------------
# a split record refuses to concatenate different formats
# ---------------------------------------------------------------------------

def _segment(tmp_path, name, width, height, fps, write_sidecar=True):
    path = str(tmp_path / name)
    with open(path, "wb") as fh:
        fh.write(b"segment")
    if write_sidecar:
        with open(path + ".format.json", "w", encoding="utf-8") as fh:
            json.dump({"width": width, "height": height, "fps": fps}, fh)
    return path


def test_matching_segment_formats_are_accepted(tmp_path):
    from real_time_manim.record import _check_segment_formats

    segs = [_segment(tmp_path, "s%d.mp4" % i, 1280, 720, 30) for i in range(3)]
    _check_segment_formats(segs, 1280, 720, 30)     # no raise


def test_a_mismatched_segment_names_the_worker_and_both_formats(tmp_path):
    from real_time_manim.record import _check_segment_formats

    good = _segment(tmp_path, "s0.mp4", 1280, 720, 30)
    bad = _segment(tmp_path, "s1.mp4", 1920, 1080, 60)
    with pytest.raises(RuntimeError) as excinfo:
        _check_segment_formats([good, bad], 1280, 720, 30)
    message = str(excinfo.value)
    assert "worker 1" in message
    assert "1920x1080@60" in message
    assert "1280x720@30" in message


def test_a_segment_without_a_format_record_is_refused(tmp_path):
    from real_time_manim.record import _check_segment_formats

    seg = _segment(tmp_path, "s0.mp4", 0, 0, 0, write_sidecar=False)
    with pytest.raises(RuntimeError, match="no readable output-format record"):
        _check_segment_formats([seg], 1280, 720, 30)


# -- what the *recorder* may pin -------------------------------------------
#
# `fast_record_scene(S, "out.mp4")` used to resolve the format to 1920x1080@60
# and pin it on every window, so a scene that wrote `MLWindow(960, 540)` was
# silently recorded at 1080p -- the same "rewrite the request" the validator
# exists to prevent.  A pin is only correct when the caller named the format.

def test_no_argument_record_leaves_the_format_to_the_scene(monkeypatch):
    from real_time_manim.record import _requested_format

    monkeypatch.delenv("RTM_RESOLUTION", raising=False)
    monkeypatch.delenv("RTM_FPS", raising=False)
    assert _requested_format(None, None, None) is None


def test_an_explicit_size_is_pinned(monkeypatch):
    from real_time_manim.record import _requested_format

    monkeypatch.delenv("RTM_RESOLUTION", raising=False)
    monkeypatch.delenv("RTM_FPS", raising=False)
    fmt = _requested_format(960, 540, None)
    assert fmt is not None and fmt[:3] == (960, 540, 60)


def test_the_environment_counts_as_naming_the_format(monkeypatch):
    from real_time_manim.record import _requested_format

    monkeypatch.delenv("RTM_FPS", raising=False)
    monkeypatch.setenv("RTM_RESOLUTION", "1080x1080")
    fmt = _requested_format(None, None, None)
    assert fmt is not None and fmt[:3] == (1080, 1080, 60)
