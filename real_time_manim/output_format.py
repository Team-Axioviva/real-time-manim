"""The output-format contract: width, height and frame rate.

RTM used to support exactly one format, 1920x1080 at 60 fps: ``MLWindow``
silently rewrote anything else back to it (and the live pipe hard-coded a
``scale=1920:1080``).  That made a requested 1280x720 render look successful
while quietly producing 1080p, and hid the reason ("RTM supports high quality
only") from the caller.

This module is the single decision point for both axes.  It accepts a wide
range and only rejects what the encoder physically cannot carry:

* width/height must be even (``yuv420p`` stores 2x2 chroma blocks), at least
  ``MIN_SIDE`` and at most ``MAX_SIDE`` pixels on a side, with at most
  ``MAX_AREA`` pixels in total (the 8K limit).
* ``fps`` must be an integer between 1 and 240.

Everything legal is honoured.  A legal pair that is *not* covered by a
baseline in ``tests/`` still renders, but ``check_format`` returns a one-line
warning so the caller can say so.  Nothing is ever rewritten.

``TESTED_SIZES`` / ``TESTED_FPS`` describe what the repository has baselines
for, not what is allowed; the two are deliberately different.

The environment defaults are ``RTM_RESOLUTION=WxH`` and ``RTM_FPS=N``.  They
only fill in a format the caller did not pass explicitly, so existing code
(``MLWindow(1920, 1080)``) keeps its exact meaning.
"""
from __future__ import annotations

import os

#: Smallest accepted side.  Below this the native vertex/strip budgets and the
#: 24 px legibility floor stop making sense, and the old renderer never ran
#: there anyway.
MIN_SIDE = 320
#: Largest accepted side (8K width).
MAX_SIDE = 7680
#: Largest accepted area: 7680x4320 (8K UHD) rounds to 33.18 M, so 33.2 M is
#: the same ceiling expressed once for any aspect ratio.
MAX_AREA = 33_200_000

#: Sizes with a measured baseline in this repository.  Outside this set is
#: legal, just not covered.
TESTED_SIZES = {
    (1920, 1080),
    (1280, 720),
    (2560, 1440),
    (3840, 2160),
    (1280, 960),
    (1080, 1080),
    (1080, 1920),
}

#: Frame rates with a measured baseline in this repository.
TESTED_FPS = {24, 25, 30, 50, 60, 120}

#: What an argument-free call means (the pre-existing behaviour).
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_FPS = 60


class OutputFormatError(ValueError):
    """A requested output size or frame rate cannot be encoded.

    The message names the rule that was broken; the old "forcing 1920x1080"
    notice only named the fallback, which is why users could not tell whether
    their size was unsupported or a bug swallowed it.
    """


def _as_int(name, value):
    """Accept an ``int`` or an integral number; reject everything else.

    ``23.5`` and the string ``"60"`` are not frame rates a command line can
    mean unambiguously, so they raise instead of being coerced (a silent
    ``int("60")`` would hide a typo such as ``"60fps"``).
    """
    if isinstance(value, bool):
        raise OutputFormatError(
            "%s must be an integer, got %r" % (name, value))
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        raise OutputFormatError(
            "%s must be an integer, got %r" % (name, value))
    if number != value:
        raise OutputFormatError(
            "%s must be an integer, got %r" % (name, value))
    return number


def _check_side(name, value):
    side = _as_int(name, value)
    if side % 2:
        raise OutputFormatError(
            "odd %s %d: yuv420p needs even dimensions (2x2 chroma blocks); "
            "choose an even %s" % (name, side, name))
    if side < MIN_SIDE:
        raise OutputFormatError(
            "%s %d is below MIN_SIDE (%d)" % (name, side, MIN_SIDE))
    if side > MAX_SIDE:
        raise OutputFormatError(
            "%s %d is above MAX_SIDE (%d)" % (name, side, MAX_SIDE))
    return side


def _check_fps(value):
    rate = _as_int("fps", value)
    if rate < 1:
        raise OutputFormatError("fps %d is below 1" % rate)
    if rate > 240:
        raise OutputFormatError("fps %d is above 240" % rate)
    return rate


def _format_set(values):
    return "{" + ", ".join(str(value) for value in sorted(values)) + "}"


def _size_set():
    return "{" + ", ".join("%dx%d" % wh for wh in sorted(TESTED_SIZES)) + "}"


def size_warning(width, height):
    """One-line notice for an untested size, or ``None`` for a covered one."""
    if (int(width), int(height)) in TESTED_SIZES:
        return None
    return ("[rtm] %dx%d is outside the tested sizes %s; it is honoured, but "
            "no baseline covers it" % (width, height, _size_set()))


def fps_warning(fps):
    """One-line notice for an untested frame rate, or ``None``."""
    if int(fps) in TESTED_FPS:
        return None
    return ("[rtm] %d fps is outside the tested rates %s; it is honoured, but "
            "no baseline covers it" % (fps, _format_set(TESTED_FPS)))


def check_format(width, height, fps):
    """Validate ``(width, height, fps)`` and return ``(w, h, fps, warnings)``.

    ``warnings`` is a list of one-line notices for a legal combination that has
    no baseline (the size and/or the frame rate is outside the tested set).
    They are informational only -- the combination is still honoured.

    Raises :class:`OutputFormatError` (a ``ValueError``) when the format cannot
    be encoded.
    """
    w = _check_side("width", width)
    h = _check_side("height", height)
    area = w * h
    if area > MAX_AREA:
        raise OutputFormatError(
            "%dx%d is %d px, above MAX_AREA (%d px); use a smaller "
            "resolution" % (w, h, area, MAX_AREA))
    rate = _check_fps(fps)
    warnings = [line for line in (size_warning(w, h), fps_warning(rate))
                if line]
    return w, h, rate, warnings


def parse_size(text):
    """``"1280x720"`` -> ``(1280, 720)`` (also accepts ``*`` and ``X``)."""
    raw = str(text).strip().lower().replace("*", "x").replace(" ", "")
    parts = raw.split("x")
    if len(parts) != 2 or not all(parts):
        raise OutputFormatError(
            "size must be WxH (for example 1280x720), got %r" % (text,))
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        raise OutputFormatError(
            "size must be two integers WxH (for example 1280x720), got %r"
            % (text,))


def _env_size():
    raw = os.environ.get("RTM_RESOLUTION", "").strip()
    if not raw:
        return None
    try:
        return parse_size(raw)
    except OutputFormatError as exc:
        raise OutputFormatError(
            "RTM_RESOLUTION must be WxH (for example 1280x720): %s" % exc)


def _env_fps():
    raw = os.environ.get("RTM_FPS", "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        raise OutputFormatError(
            "RTM_FPS must be an integer (for example 30), got %r" % raw)


def resolve_format(width=None, height=None, fps=None):
    """Fill missing axes from the environment/defaults, then validate.

    Explicit arguments always win; ``RTM_RESOLUTION`` / ``RTM_FPS`` only
    supply what the caller left as ``None``.  Returns the same
    ``(w, h, fps, warnings)`` tuple as :func:`check_format`.
    """
    if width is None and height is None:
        env = _env_size()
        if env is not None:
            width, height = env
    if width is None:
        width = DEFAULT_WIDTH
    if height is None:
        height = DEFAULT_HEIGHT
    if fps is None:
        fps = _env_fps()
    if fps is None:
        fps = DEFAULT_FPS
    return check_format(width, height, fps)


def frame_width_for(width, height, frame_height=8.0):
    """The manim frame width that matches a ``width`` x ``height`` surface.

    ManimCE's rule is ``frame_width = frame_height * pixel_width /
    pixel_height``; a 16:9 surface therefore keeps the 14.222 x 8 frame, while
    4:3 / 1:1 / portrait change the visible manim width (and so every
    ``to_edge`` / ``to_corner``) exactly as CE does.
    """
    return float(frame_height) * float(width) / float(height)


def apply_frame_config(width, height, frame_height=None):
    """Point manim's global config at a ``width`` x ``height`` output.

    Returns ``(previous_frame_width, previous_pixel_width,
    previous_pixel_height)`` so the window can restore them on close.  The
    derivation is deliberately ``config.frame_height * w / h`` (see
    :func:`frame_width_for`), not a pixel-aspect shortcut: at 854x480 those two
    differ by 0.076 % and manim places every curve by the former.
    """
    from manim import config

    previous = (config.frame_width, config.pixel_width, config.pixel_height)
    height_units = config.frame_height if frame_height is None else frame_height
    config.frame_width = frame_width_for(width, height, height_units)
    config.pixel_width = int(width)
    config.pixel_height = int(height)
    return previous


def restore_frame_config(previous):
    """Undo :func:`apply_frame_config`."""
    if previous is None:
        return
    from manim import config

    frame_width, pixel_width, pixel_height = previous
    config.frame_width = frame_width
    config.pixel_width = int(pixel_width)
    config.pixel_height = int(pixel_height)
