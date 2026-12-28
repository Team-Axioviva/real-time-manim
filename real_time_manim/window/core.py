"""Construction and per-frame synchronisation of the render window.

Owns the DLL binding, the camera publish path and `sync`, the entry
point that walks the scene once per frame."""

import ctypes
import hashlib
import math
import os
import sys
from typing import TYPE_CHECKING

import numpy as np
from manim.utils.iterables import list_update

from real_time_manim.output_format import (
    DEFAULT_FPS,
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    apply_frame_config,
    resolve_format,
)
from real_time_manim.window.paint_order import (
    _PaintQueue,
    depth_key,
    family_index,
    foreground_mobjects_of,
    scan_z_index,
)
from real_time_manim.render.util import (
    next_shade_generation,
    precompute_face_shading,
)
from real_time_manim.window.scene import _RASTER_TOKEN, _raster_debug

if TYPE_CHECKING:
    from manim import Scene


# Texture token for the per-play static bake (#85).  Per-mobject tokens are
# small counter values (render/image.py), and the custom-camera raster uses
# 0xCA11E4A5, so this cannot collide.
_STATIC_TOKEN = 0x5A71C1A7

# Bloom/tonemap (native post pass).  Off unless asked for; the env route lets a
# fast record opt in without touching scene code.
_POST_TONEMAPS = {"none": 0, "aces": 1, "reinhard": 2}
_POST_DEFAULTS = {
    "bloom": 0.60,
    "threshold": 0.82,
    "knee": 0.12,
    "exposure": 1.0,
    "radius": 1.6,
    "tonemap": "none",
}


def _post_from_env():
    """Post kwargs from ``RTM_POST*``, or ``None`` when disabled."""
    raw = os.environ.get("RTM_POST", "").strip().lower()
    if raw in ("", "0", "false", "no", "off"):
        return None
    params = dict(_POST_DEFAULTS)
    if raw in _POST_TONEMAPS:
        params["tonemap"] = raw
    tonemap = os.environ.get("RTM_POST_TONEMAP", "").strip().lower()
    if tonemap:
        params["tonemap"] = tonemap
    for key, env in (("bloom", "RTM_POST_BLOOM"),
                     ("threshold", "RTM_POST_THRESHOLD"),
                     ("knee", "RTM_POST_KNEE"),
                     ("exposure", "RTM_POST_EXPOSURE"),
                     ("radius", "RTM_POST_RADIUS")):
        value = os.environ.get(env)
        if value is None or not value.strip():
            continue
        try:
            params[key] = float(value)
        except ValueError:
            raise ValueError("%s must be a number, got %r" % (env, value))
    return params


def _raise_init_failed():
    """Explain a failed window/device creation in terms the platform implies.

    The generic "Vulkan_Init failed" sent Linux users looking at their GPU
    driver when the actual problem was a missing DISPLAY (a server, a container,
    a bare SSH session).
    """
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        raise RuntimeError(
            "no X11 display: DISPLAY is unset, so the renderer cannot open a "
            "window. real-time-manim needs a desktop session; on a headless "
            "machine run it under Xvfb (Xvfb :99 & DISPLAY=:99 python ...) or "
            "on a machine with a display."
        )
    raise RuntimeError("Vulkan window initialization failed")


def _set_device_env(device):
    """Point the native GPU picker at ``device`` (``RTM_VULKAN_DEVICE``).

    ``device`` is an index, a type (``discrete`` / ``integrated``), or part of
    a device name; see ``PickPhysicalDevice`` in native/vulkan_init.c.  ``None``
    leaves the process default alone (which already prefers a discrete GPU).
    """
    if device is not None:
        os.environ["RTM_VULKAN_DEVICE"] = str(device)


def _paint_depth_for(key):
    """The native paint depth a unit's camera-space ``key`` maps to.

    Module level (not a method) because `_set_paint_depth` is copied onto
    stand-in windows in the tests and has to keep working without the rest of
    the mixin.
    """
    depth = 0.0
    try:
        finite = math.isfinite(float(key))
    except (TypeError, ValueError):
        finite = False
    if finite:
        try:
            from real_time_manim.camera_state import get_viewport
            viewport = get_viewport()
        except Exception:
            viewport = None
        if viewport is not None:
            focal = getattr(viewport, "focal_distance", None)
            scale = (abs(focal) if focal and abs(focal) > 1e-6
                     else max(float(getattr(viewport, "height", 8.0)), 1.0))
            depth = 0.5 - 0.5 * float(key) / scale
            depth = min(max(depth, 0.0), 1.0)
    return depth


def resolve_window_format(w=None, h=None, fps=None, override=None):
    """The ``(w, h, fps, warnings)`` a window is built with.

    Split out of ``CoreMixin.__init__`` so the precedence is testable without a
    GPU: a recording context (``override``) pins the format, explicit arguments
    beat the environment, and the environment beats the defaults.
    """
    if override is not None:
        override_w, override_h, override_fps = override
        if override_w is not None:
            w = override_w
        if override_h is not None:
            h = override_h
        if override_fps is not None:
            fps = override_fps
    return resolve_format(w, h, fps)


class CoreMixin:
    # The format an argument-free window means.  These are defaults, not a
    # supported set: `check_format` in `output_format` accepts a wide range and
    # only refuses what the encoder cannot carry.  They used to be a hard cap
    # that silently rewrote every other request -- a 1280x720 render came out
    # 1080p with only a one-line notice, and the caller could not tell whether
    # the size was unsupported or a bug swallowed it.
    SUPPORTED_WIDTH = DEFAULT_WIDTH
    SUPPORTED_HEIGHT = DEFAULT_HEIGHT
    SUPPORTED_FPS = DEFAULT_FPS
    # A recording context (FrameServer / record_*) can pin the output format for
    # the window the scene is about to build: the encoder is already told that
    # size, so the drawable must match or the pipe shears.  ``None`` means "use
    # the explicit arguments / environment / defaults".
    _format_override = None
    # When True, play() records a timeline instead of rendering (see play()).
    _schedule_mode = False
    # Windows created while this is True are built hidden (never shown), so
    # offline work -- frame export, fast record, batch rendering -- does not pop
    # windows onto the desktop.  Set it around a scene run, then restore.
    _hidden_default = False
    # Set by fast_record_scene for hidden offline records: Windows builds use
    # an offscreen image target instead of a Win32 swapchain (no present).
    _headless_default = False
    # Every constructed window is registered here (used by frames.FrameServer
    # to grab the window a scene created for itself).
    _registry = []


    def __init__(self, w=None, h=None, hidden=None, *, fps=None,
                 device=None):
        # NB: a bare class-level name is NOT in scope inside a method body
        # (class namespaces are not enclosing scopes) -- these must be `self.`.
        _set_device_env(device)
        # The output may be pinned by whoever owns the encoder.  This is not a
        # silent rewrite of the user's request: FrameServer/record_* set it
        # together with the ffmpeg command, and the alternative (drawing one
        # size and piping another) is the shear this guard prevents.
        w, h, fps, warnings = resolve_window_format(
            w, h, fps, type(self)._format_override)
        for line in warnings:
            print(line)
        if hidden is None:
            hidden = bool(getattr(type(self), '_hidden_default', False))

        # Native Vulkan state is process-global (g_inst/g_dev/g_swapchain), so
        # a second window must not silently tear down the first.  Fail loudly
        # until the native layer grows a per-window context.
        active = [w for w in type(self)._registry
                  if not getattr(w, '_closed', False)]
        if active:
            raise RuntimeError(
                "RTM supports one MLWindow per process; close the existing "
                "window before creating another. Multi-window recording is "
                "not supported by the native backend yet."
            )

        self.hidden = bool(hidden)
        self._closed = False
        self.win_w = w
        self.win_h = h
        # The *requested* output, which the window manager cannot change.  The
        # live recorder scales a screen-clamped/Retina/resized drawable back to
        # this; using `win_w` instead would leak whatever tile size the WM
        # happened to pick (observed 1419x1713 on a tiling desktop, which
        # libx264 then rejected as an odd yuv420p frame).
        self.output_w = w
        self.output_h = h
        self.fps = fps
        self._previous_frame_config = None
        self.frame_count = 0
        self.scene: Scene | None = None
        self._active_anims = []
        # Static layer (#85): the roots a play never changes are baked once
        # into a texture and re-sampled instead of re-submitted every frame.
        # ``_static_baked_ids`` is the set of root ids inside the bake; sync()
        # paints every OTHER root.  ``_static_key`` is the (viewport, clear
        # colour) the bake is valid for -- if either changes the layer is
        # dropped and the frame falls back to the ordinary full paint.
        self._static_layer = None        # (digest, w, h, ctypes buffer)
        self._static_baked_ids = None
        self._static_key = None
        self._clear_rgb = None
        # Native lit-mesh light/material.  direction=None means "derive it from
        # the camera's light_source each frame".
        self._mesh_light = {
            "direction": None,
            "ambient": 0.35,
            "diffuse": 0.75,
            "specular": 0.0,
            "shininess": 32.0,
        }
        # Aggregate diagnostics (`RTM_DIAGNOSTICS=1`): one line per play with
        # the static layer state, the largest mesh batch and texture uploads.
        self._diag_play_no = 0
        self._diag_play_static = False
        self._diag_play_mesh = 0
        self._diag_tex_uploads = 0
        # Native bloom/tonemap (off by default; RTM_POST=1 opts in).
        self._post_enabled = False
        self._post_params = dict(_POST_DEFAULTS)
        # Schedule mode (2.0.0): when the class flag _schedule_mode is True,
        # play() records animations on a global timeline instead of rendering,
        # so any frame can later be produced on demand via build_timeline().
        self._sched = []          # list of (start_seconds, animation)
        self._cursor = 0.0        # current end of the recorded timeline
        self._defer_close = bool(getattr(type(self), '_schedule_mode', False))
        self._recording = False
        self._record_dir = None
        self._record_frame_idx = 0
        self._record_path = None
        self._record_fps = 60

        # Fast offline record — renders at full speed via simulated time
        self._fast_record = False
        self._fast_record_path = None
        self._fast_record_fps = 60
        self._fast_record_sim_time = 0.0
        self._fast_record_frame_idx = 0
        self._fast_record_segment = None  # (start_frame, end_frame) or None for all

        dll_path = _resolve_native_library()

        self.dll = ctypes.CDLL(dll_path)

        self.dll.Vulkan_Init.restype = ctypes.c_int
        self.dll.Vulkan_Init.argtypes = [ctypes.c_int, ctypes.c_int]
        self.dll.Vulkan_Tick.restype = ctypes.c_int
        self.dll.Vulkan_Tick.argtypes = []
        self.dll.Vulkan_Shutdown.restype = None
        self.dll.Vulkan_Shutdown.argtypes = []
        self.dll.ClearShapes.restype = None
        self.dll.ClearShapes.argtypes = []

        self.dll.AddRect.restype = None
        self.dll.AddRect.argtypes = [
            ctypes.c_float, ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float,
        ]
        _classify = getattr(self.dll, "ClassifyCircleRun", None)
        if _classify is not None:
            _classify.restype = ctypes.c_int
            _classify.argtypes = [
                ctypes.POINTER(ctypes.c_double),
                ctypes.c_int,
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_ubyte),
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_double),
            ]
        self._classify_circles = _classify

        _bezier_run = getattr(self.dll, "AddBezierRun", None)
        if _bezier_run is not None:
            _bezier_run.restype = None
            _bezier_run.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_void_p),   # per-glyph world points
                ctypes.POINTER(ctypes.c_int),      # point counts
                ctypes.POINTER(ctypes.c_float),    # frame scale
                ctypes.POINTER(ctypes.c_float),    # screen origin x
                ctypes.POINTER(ctypes.c_float),    # screen origin y
                ctypes.POINTER(ctypes.c_float),    # parent offset x
                ctypes.POINTER(ctypes.c_float),    # parent offset y
                ctypes.POINTER(ctypes.c_float),    # baseline shift y
                # double** (platform.h: `const double *const *fill_rows`).
                # It was declared as `c_void_p*`, which is the same 8-byte
                # pointer at runtime but not what the C prototype says -- the
                # binding checker flags it once it is allowed to run (#170).
                ctypes.POINTER(ctypes.POINTER(ctypes.c_double)),
                ctypes.POINTER(ctypes.c_int),      # fill row counts
                ctypes.POINTER(ctypes.POINTER(ctypes.c_double)),
                ctypes.POINTER(ctypes.c_int),      # stroke row counts
                ctypes.POINTER(ctypes.c_float),    # animation alpha
            ]
        self._add_bezier_run = _bezier_run
        _bezier_run_packed = getattr(self.dll, "AddBezierRunPacked", None)
        if _bezier_run_packed is not None:
            _bezier_run_packed.restype = None
            _bezier_run_packed.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_double),   # packed world points
                ctypes.POINTER(ctypes.c_int),      # point counts
                ctypes.c_float, ctypes.c_float,    # scale, ax
                ctypes.c_float, ctypes.c_float,    # ay, offx
                ctypes.c_float, ctypes.c_float,    # offy, bdy
                ctypes.POINTER(ctypes.c_double),   # fill rgba rows
                ctypes.POINTER(ctypes.c_double),   # stroke rgb rows
                ctypes.POINTER(ctypes.c_float),    # animation alpha
            ]
        self._add_bezier_run_packed = _bezier_run_packed
        #: The DLL object the bindings above were made against.  The glyph-run
        #: batch is only used while `self.dll` is still that object, so a
        #: swapped-in recorder (the replay cache, the tests) keeps seeing the
        #: per-glyph `AddBezierPath` calls it expects.
        self._native_dll = self.dll

        _circle_run = getattr(self.dll, "AddCircleRun", None)
        if _circle_run is not None:
            _circle_run.restype = ctypes.c_int
            _circle_run.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_double),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_double),
            ]
        self._add_circle_run = _circle_run

        _face_run = getattr(self.dll, "AddFaceRun", None)
        if _face_run is not None:
            _face_run.restype = None
            _face_run.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_float),    # 16 screen points per face
                ctypes.POINTER(ctypes.c_float),    # per-face paint depth
                ctypes.POINTER(ctypes.c_float),    # outline points per face
                ctypes.c_int,                      # outline point stride
                ctypes.POINTER(ctypes.c_int),      # outline point counts
                ctypes.POINTER(ctypes.c_float),    # per-face outline alpha
                ctypes.POINTER(ctypes.c_int),      # outline rgb
                ctypes.POINTER(ctypes.c_int),      # outline width
                ctypes.POINTER(ctypes.c_int),      # fill rgb
                ctypes.POINTER(ctypes.c_int),      # fill rgb, second stop
                ctypes.POINTER(ctypes.c_float),    # gradient axis gx1,gy1,gx2,gy2
                ctypes.POINTER(ctypes.c_float),    # fill alpha
                ctypes.POINTER(ctypes.c_ubyte),    # show_fill
                ctypes.POINTER(ctypes.c_float),    # animation alpha
            ]
        self._add_face_run = _face_run

        _paint_tris = getattr(self.dll, "AddPaintTriangles", None)
        if _paint_tris is not None:
            _paint_tris.restype = None
            _paint_tris.argtypes = [
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_float,
                ctypes.c_float,
                ctypes.c_float,
            ]
        self._add_paint_triangles = _paint_tris

        _paint_tri_check = getattr(self.dll, "CheckPaintTriangleBatch", None)
        if _paint_tri_check is not None:
            _paint_tri_check.restype = ctypes.c_int
            _paint_tri_check.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.POINTER(ctypes.c_double)),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_double),
                ctypes.c_double,
                ctypes.POINTER(ctypes.c_double),
            ]
        self._check_paint_triangles = _paint_tri_check

        _circles = getattr(self.dll, "AddCircles", None)
        if _circles is not None:
            _circles.restype = None
            _circles.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_float),
            ]
        self._add_circles = _circles

        self.dll.AddCircle.restype = None
        self.dll.AddCircle.argtypes = [
            ctypes.c_float, ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float,
        ]
        self.dll.AddLine.restype = None
        self.dll.AddLine.argtypes = [
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_float,
        ]
        self.dll.AddLineStrip.restype = None
        self.dll.AddLineStrip.argtypes = [
            ctypes.POINTER(ctypes.c_float),
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_int,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_float,
        ]
        # Exact-width strip (see draw_line.c AddLineStripF).  Optional: an
        # older library only has the integer entry, and add_line_strip() falls
        # back to it.
        _strip_f = getattr(self.dll, "AddLineStripF", None)
        if _strip_f is not None:
            _strip_f.restype = None
            _strip_f.argtypes = [
                ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float),
                ctypes.c_int,
                ctypes.c_float,
                ctypes.c_int, ctypes.c_int,
                ctypes.c_int,
                ctypes.c_float,
            ]
        # Batched strips (draw_line.c AddLineStrips): one call per segment
        # count instead of one per circle/glyph.  Optional -- an older library
        # keeps the per-strip loop.
        _strips = getattr(self.dll, "AddLineStrips", None)
        if _strips is not None:
            _strips.restype = None
            _strips.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_float),
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_float),
            ]
        self._add_line_strips = _strips

        _rotate_pts = getattr(self.dll, "RotatePointsAboutCenter", None)
        if _rotate_pts is not None:
            _rotate_pts.restype = None
            _rotate_pts.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_double, ctypes.c_double,
                ctypes.c_double, ctypes.c_double,
            ]
            from real_time_manim.utils.rotate import set_rotate_z
            if not set_rotate_z(_rotate_pts):
                print("[rtm] native rotate does not match numpy's rounding "
                      "on this build; using the numpy path")
        _rotate_3d = getattr(self.dll, "RotatePoints3D", None)
        if _rotate_3d is not None:
            _rotate_3d.restype = None
            _rotate_3d.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_double, ctypes.c_double, ctypes.c_double,
            ]
            from real_time_manim.utils.rotate import set_rotate_3d
            set_rotate_3d(_rotate_3d)

        self.dll.AddEllipse.restype = None
        self.dll.AddEllipse.argtypes = [
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float,
        ]
        self.dll.AddPolygon.restype = None
        self.dll.AddPolygon.argtypes = [
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_int,
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int,
        ]
        self.dll.AddDashedLine.restype = None
        self.dll.AddDashedLine.argtypes = [
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_float,
            ctypes.c_float,
        ]
        self.dll.AddPoint.restype = None
        self.dll.AddPoint.argtypes = [
            ctypes.c_float, ctypes.c_float,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float,
            ctypes.c_float,
        ]
        self.dll.AddBezierPath.restype = None
        self.dll.AddBezierPath.argtypes = [
            ctypes.POINTER(ctypes.c_float), ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float,
            ctypes.c_float, ctypes.c_int, ctypes.c_int,
            ctypes.c_float,
            # second fill stop + its screen-space axis (straight-alpha gradient)
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
        ]

        self.dll.SaveScreenshot.restype = ctypes.c_int
        self.dll.SaveScreenshot.argtypes = [ctypes.c_char_p]

        # Textured quads (plan 4.4B): one stable token per mobject owning a GPU
        # texture slot, refreshed only when the pixel digest changes.
        self.dll.AddImageQuad.restype = None
        self.dll.AddImageQuad.argtypes = [
            ctypes.c_ulonglong, ctypes.c_ulonglong,
            ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int, ctypes.c_int,
            ctypes.POINTER(ctypes.c_float), ctypes.c_float,
        ]

        # Frame clear colour (manim's `camera.background_color`).  Optional: a DLL
        # built before this existed simply keeps clearing to black.
        _set_background = getattr(self.dll, 'SetBackgroundColor', None)
        if _set_background is not None:
            _set_background.restype = None
            _set_background.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float]
        self._set_background = _set_background

        # Hidden-window init and show/hide.  Both platforms export them today,
        # but bind them defensively: an older bundled library may lack them,
        # and the call sites already getattr-guard.
        _set_visible = getattr(self.dll, 'Vulkan_SetWindowVisible', None)
        if _set_visible is not None:
            _set_visible.restype = None
            _set_visible.argtypes = [ctypes.c_int]
        _init_ex = getattr(self.dll, 'Vulkan_InitEx', None)
        if _init_ex is not None:
            _init_ex.restype = ctypes.c_int
            _init_ex.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]

        init_ex = _init_ex
        try:
            if self.hidden and init_ex is not None:
                # Create the window without ever showing it: offline work
                # (frame export, fast record) must not pop a window up.
                init_headless = (getattr(type(self), "_headless_default", False)
                                 and getattr(self.dll, "Vulkan_InitHeadless", None)
                                 is not None)
                if init_headless:
                    init_headless_fn = self.dll.Vulkan_InitHeadless
                    init_headless_fn.restype = ctypes.c_int
                    init_headless_fn.argtypes = [ctypes.c_int, ctypes.c_int]
                    if not init_headless_fn(w, h):
                        _raise_init_failed()
                elif not init_ex(w, h, 1):
                    _raise_init_failed()
            else:
                if self.dll.Vulkan_Init(w, h) != 1:
                    _raise_init_failed()
                if self.hidden:
                    # Older DLL without hidden creation: hide right after
                    # building.
                    self.set_visible(False)
        except Exception:
            # Native init can fail after creating the window/instance.  Tear
            # the partial state down before propagating, so the registry and
            # the process don't keep a half-initialized window.
            try:
                self.dll.Vulkan_Shutdown()
            except Exception:
                pass
            raise
        type(self)._registry.append(self)
        # Manim's frame is the *visible* manim-space rectangle; derive its
        # width from this surface's aspect so a 4:3 / 1:1 / portrait output
        # frames what CE would (16:9 keeps today's 14.222 x 8 exactly).  The
        # previous values are restored in `close()` so a closed window cannot
        # leave its aspect on the global config for the rest of the process.
        # Set only after a successful native init: a failed window must not
        # leave the process configured for a surface that was never created.
        self._previous_frame_config = apply_frame_config(w, h)

        # Opt-in via environment so a fast record can enable it without scene
        # code; set_post() remains the explicit API.
        _post = _post_from_env()
        if _post is not None:
            self.set_post(**_post)

    @property
    def hwnd(self):
        """This window's Win32 handle (``None`` off Windows / before init).

        The DLL never exports the handle, so it is looked up by class+title
        (``window/win32.py``) and cached -- ``recording.py`` and the frame
        preview both need it to talk to the OS window.
        """
        from real_time_manim.window import win32

        cached = getattr(self, "_hwnd_cache", None)
        if cached and win32.user32 is not None:
            import ctypes
            if win32.user32.IsWindow(cached):
                return cached
            self._hwnd_cache = None
        found = win32.find_video_hwnd()
        self._hwnd_cache = found
        return found

    def _publish_background_color(self, scene):
        """Hand native the frame's clear colour.

        manim lets a scene override it (`self.camera.background_color`, falling
        back to `config.background_color`); the native side used to hard-code
        black, so a scene with a light background rendered on black (measured on
        the gallery logo scene: CE luma 220 vs RTM 9.5, the largest mismatch in
        the suite).

        `camera.background_opacity` is deliberately *not* applied here.  In CE it
        only rides in the frame's alpha channel: the background pixels keep the
        colour at full strength and the alpha is dropped by the opaque
        (yuv420p) video writer, so the video shows the full colour whatever the
        opacity.  Scaling the clear colour by it (the earlier behaviour) made
        RTM disagree with CE: on `01-场景与相机/相机/01-Camera-background` the
        background read RTM `(16,34,55)` vs CE `(29,57,93)` for 48 frames after
        `background_opacity = 0.6` was set.  RTM only writes opaque video, so it
        publishes the colour unscaled and stays frame-exact with CE.
        """
        setter = getattr(self, "_set_background", None)
        if setter is None:
            return
        camera = getattr(scene, "camera", None)
        colour = getattr(camera, "background_color", None)
        if colour is None:
            try:
                from manim import config as _config
                colour = _config["background_color"]
            except Exception:
                return
        try:
            if isinstance(colour, str):
                from manim.utils.color.core import ManimColor
                colour = ManimColor(colour)
            rgb = colour.to_rgb() if hasattr(colour, "to_rgb") else colour
            values = [float(v) for v in list(rgb)[:3]]
        except Exception:
            return
        if len(values) == 3:
            setter(*values)
            # Remembered for the static layer: the bake embeds this clear colour,
            # so an animated background must invalidate it (see sync).
            self._clear_rgb = tuple(round(v, 6) for v in values)

    @staticmethod
    def _camera_needs_raster(scene, cam):
        """True for a Camera subclass that redefines how a frame is captured.

        Only *unhandled* subclasses qualify (plan 5.4): a Camera that overrides
        ``capture_mobjects``/``get_frame`` can apply arbitrary per-pixel effects that
        no vector pipeline can express, but the ones RTM already models properly --
        MovingCamera (5.1), ThreeDCamera (5.2) -- must keep the vector path, or every
        camera scene would silently become a slow full-screen rasterisation.
        """
        try:
            from manim.camera.camera import Camera as _BaseCamera
        except Exception:                              # pragma: no cover
            return False
        if type(cam) is _BaseCamera:
            return False
        handled = set()
        for module, names in (
                ("manim.camera.moving_camera", ("MovingCamera",)),
                ("manim.camera.three_d_camera", ("ThreeDCamera", "SpecialThreeDCamera")),
                ("manim.camera.mapping_camera", ("MappingCamera", "OldMultiCamera")),
        ):
            for name in names:
                try:
                    mod = __import__(module, fromlist=[name])
                    handled.add(getattr(mod, name))
                except Exception:
                    pass
        # A camera that renders *other cameras* into image mobjects composites a
        # second viewport inside its own frame (ZoomedScene's MultiCamera does
        # this in capture_mobjects, inset included).  There is no vector
        # equivalent, and it must be checked before the MovingCamera exemption
        # below -- MultiCamera *is* a MovingCamera.  The list is empty until
        # activate_zooming() runs, so un-zoomed scenes keep the vector path.
        if getattr(cam, "image_mobjects_from_cameras", None):
            return True
        if isinstance(cam, tuple(handled)) or getattr(cam, "zoomed_display", None) is not None:
            return False
        for klass in type(cam).__mro__:
            if klass is _BaseCamera:
                break
            if "capture_mobjects" in klass.__dict__ or "get_frame" in klass.__dict__:
                return True
        return False

    def _rasterise_custom_camera(self, scene):
        """Draw a custom camera's frame as one textured quad (plan 5.4).

        The scene's *own* camera does the rasterising, so whatever the subclass does
        to the pixels is included by construction.  Correct but slow: one
        rasterisation per frame, which is the accepted price of a fallback.
        Returns True when it drew the frame.
        """
        cam = getattr(scene, "camera", None)
        needs = cam is not None and self._camera_needs_raster(scene, cam)
        _raster_debug(f"camera={type(cam).__name__ if cam is not None else None} "
                      f"needs_raster={needs}")
        if not needs:
            return False
        try:
            reset = getattr(cam, "reset", None)
            if callable(reset):
                reset()                                # clear the previous frame
            # Rasterise at the window's own resolution.  manim's camera is built
            # from config.pixel_* (1920x1080 by default in this harness) while
            # the window is 854x480, so the fallback was rasterising ~5x the
            # pixels and only then downscaling: moving/zoomed scenes cost seconds
            # per frame (MovingZoomedSceneAround's 180 frames exceeded the 600 s
            # harness timeout) and a downscaled raster is blurrier than CE's own
            # 854x480 render.
            try:
                if (int(cam.pixel_width) != self.win_w
                        or int(cam.pixel_height) != self.win_h):
                    cam.reset_pixel_shape(self.win_h, self.win_w)
            except Exception:
                pass
            cam.capture_mobjects(list(scene.mobjects))
            pixels = np.asarray(cam.pixel_array, dtype=np.float32)
        except Exception as exc:
            _raster_debug(f"  capture failed: {type(exc).__name__}: {exc}")
            return False                               # fall back to the vector path
        if pixels.ndim != 3 or pixels.shape[2] < 3:
            _raster_debug(f"  unusable pixel_array: {getattr(pixels, 'shape', None)}")
            return False
        _raster_debug(f"  pixels {pixels.shape} min={float(pixels.min()):.3f} "
                      f"max={float(pixels.max()):.3f} mean={float(pixels.mean()):.3f}")

        rgb = pixels[..., :3]
        if float(rgb.max()) <= 1.0 + 1e-3:              # manim hands back 0..1 floats
            rgb = rgb * 255.0
        image = np.empty(pixels.shape[:2] + (4,), dtype=np.uint8)
        image[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        # The rasterised frame is already composited over the background, and
        # manim's own writer takes the RGB and ignores the alpha channel.  RTM
        # draws it as a texture blended with SRC_ALPHA, so a camera alpha below
        # 255 dimmed the whole frame (measured MovingZoomedSceneAround: every
        # white texel came back (251,253,250) instead of (255,255,255) and
        # (10,10,10) became (4,6,3), a uniform -1.9% and 220 -> 756 distinct
        # colours).  Force it opaque to match CE.
        image[..., 3] = 255

        height, width = image.shape[:2]
        data = np.ascontiguousarray(image)
        buf = (ctypes.c_ubyte * data.nbytes).from_buffer_copy(data.tobytes())
        quad = (ctypes.c_float * 8)(
            0.0, 0.0, float(self.win_w), 0.0,
            float(self.win_w), float(self.win_h), 0.0, float(self.win_h))
        key = int.from_bytes(hashlib.blake2b(data.tobytes(), digest_size=8).digest(),
                             "little")
        self.dll.AddImageQuad(_RASTER_TOKEN, key, buf, int(width), int(height), quad, 1.0)
        return True

    def set_mesh(self, mesh):
        """Attach depth-tested 3D geometry to the window.

        ``mesh`` is a ``MeshBatch``, a ``MeshMobject``, a ``MeshGroup``, or a
        list/tuple of batches (shorthand for ``MeshGroup(*mesh)``); pass
        ``None`` (or call :meth:`clear_mesh`) to detach it.

        The geometry is submitted before the painter primitives, so a mesh can
        occlude itself per pixel while 2D overlays still paint on top.  Several
        batches share one native batch and one depth buffer: list order is draw
        order (and therefore transparency order), while opaque quads are
        resolved per pixel.
        """
        if isinstance(mesh, (list, tuple)):
            from real_time_manim.mesh import MeshGroup
            mesh = MeshGroup(*mesh)
        self._mesh = mesh

    def clear_mesh(self):
        """Detach the ``MeshBatch`` attached with :meth:`set_mesh`."""
        self._mesh = None

    def _set_face_depth(self, key):
        """Record a face-run unit's depth for the run sender, publish later.

        `AddFaceRun` sets `g_paint_z` per face, so the 9,800 units of a
        Surface do not each need their own `SetPaintDepth` crossing.
        """
        self._paint_depth_value = _paint_depth_for(key)

    def _set_paint_depth(self, key):
        """Publish one paint unit's depth (camera-space z) to native.

        The native painter records the value with each queued primitive; its
        pipeline depth-tests (without writing) against the mesh.  ``inf`` is
        the queue's 2D/text marker and maps to 0 (in front), preserving the
        old "overlays always on top" behaviour.
        """
        setter = getattr(self.dll, "SetPaintDepth", None)
        if setter is None:
            return
        depth = _paint_depth_for(key)
        # The face-run sender replays many units inside one native call, so it
        # records the depth each unit would have published and sets it there.
        self._paint_depth_value = depth
        setter.argtypes = [ctypes.c_float]
        setter.restype = None
        setter(float(depth))

    def set_mesh_light(self, direction=None, *, ambient=None, diffuse=None,
                       specular=None, shininess=None):
        """Set the light/material for lit meshes (``MeshBatch(lit=True)``).

        Args:
            direction: camera-space direction *towards* the light, or ``None``
                to derive it each frame from the camera's ``light_source``.
            ambient: flat light added everywhere (default 0.35).
            diffuse: Lambert term scale (default 0.75).
            specular: Blinn-Phong highlight scale (default 0.0).
            shininess: highlight exponent (default 32).

        Only affects ``lit=True`` / ``normals=`` geometry; unlit batches and
        ``MeshMobject.from_surface(shade=True)`` (CPU-baked lighting) are
        untouched.
        """
        params = dict(self._mesh_light)
        if direction is not None:
            values = [float(v) for v in direction]
            if len(values) != 3 or not np.all(np.isfinite(values)):
                raise ValueError("direction must be three finite numbers")
            params["direction"] = tuple(values)
        for key, value in (("ambient", ambient), ("diffuse", diffuse),
                           ("specular", specular), ("shininess", shininess)):
            if value is None:
                continue
            value = float(value)
            if not np.isfinite(value):
                raise ValueError("%s must be finite" % key)
            params[key] = value
        self._mesh_light = params
        return self

    def _apply_mesh_light(self, viewport):
        setter = getattr(self.dll, "SetMeshLight", None)
        if setter is None:
            return
        params = self._mesh_light
        direction = params["direction"]
        if direction is None:
            direction = (0.3, -0.5, 0.8)
            light = getattr(viewport, "light_source", None)
            if light is not None:
                center = getattr(viewport, "frame_center", (0.0, 0.0, 0.0))
                world = np.asarray(light, dtype=float) - np.asarray(
                    center, dtype=float)
                rot = getattr(viewport, "rotation", None)
                if rot is not None:
                    world = np.asarray(rot, dtype=float) @ world
                length = float(np.linalg.norm(world))
                if length > 1e-6:
                    direction = tuple(world / length)
        setter.argtypes = [
            ctypes.c_float, ctypes.c_float, ctypes.c_float,
            ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
        ]
        setter.restype = None
        setter(
            float(direction[0]), float(direction[1]), float(direction[2]),
            float(params["ambient"]), float(params["diffuse"]),
            float(params["specular"]), float(params["shininess"]),
        )

    def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
                 exposure=None, radius=None, tonemap=None):
        """Enable or disable native bloom + tonemap for this window.

        Args:
            enabled: ``False`` restores the untouched scene path (no copy, no
                post pass).  Values are kept, so a later ``set_post()``
                re-enables the same look.
            bloom: bloom strength added to the scene (default 0.6).
            threshold: bright-pass luma threshold in 0..1 (default 0.82).
            knee: soft-knee width around ``threshold`` (default 0.12).
            exposure: multiplier before the tone curve (default 1.0).
            radius: blur radius in half-resolution texels (default 1.6).
            tonemap: ``"none"``, ``"aces"`` or ``"reinhard"``.

        The pass runs after the scene is resolved and before readback/present,
        so screenshots and recorded video include it.  On a native library
        without ``SetPost`` this is a silent no-op.
        """
        params = dict(self._post_params)
        for key, value in (("bloom", bloom), ("threshold", threshold),
                           ("knee", knee), ("exposure", exposure),
                           ("radius", radius)):
            if value is not None:
                params[key] = float(value)
        if tonemap is not None:
            key = str(tonemap).strip().lower()
            if key not in _POST_TONEMAPS:
                raise ValueError(
                    "unknown tonemap %r (choose from %s)"
                    % (tonemap, ", ".join(sorted(_POST_TONEMAPS))))
            params["tonemap"] = key
        for key in ("bloom", "threshold", "knee", "exposure", "radius"):
            if not np.isfinite(params[key]):
                raise ValueError("post %s must be finite" % key)

        self._post_enabled = bool(enabled)
        self._post_params = params

        setter = getattr(self.dll, "SetPost", None)
        if setter is not None:
            setter.argtypes = [
                ctypes.c_int,
                ctypes.c_float, ctypes.c_float, ctypes.c_float,
                ctypes.c_float, ctypes.c_float,
                ctypes.c_int,
            ]
            setter.restype = None
            setter(
                int(self._post_enabled),
                params["threshold"], params["knee"], params["bloom"],
                params["exposure"], params["radius"],
                _POST_TONEMAPS[params["tonemap"]],
            )
        return self

    # ------------------------------------------------------------------
    # Static layer (#85)
    # ------------------------------------------------------------------
    @staticmethod
    def _viewport_key(viewport):
        """A hashable snapshot of everything a paint depends on.

        The static bake is only valid while the camera looks at the same
        rectangle from the same angle with the same light; anything else
        (a moving camera, a ThreeDCamera turn) has to repaint the roots.
        """
        if viewport is None:
            return None
        rot = viewport.rotation
        light = viewport.light_source
        return (
            viewport.center,
            viewport.height,
            viewport.unit_height,
            None if rot is None else np.asarray(rot, dtype=float).tobytes(),
            viewport.frame_center,
            viewport.focal_distance,
            viewport.exponential,
            None if light is None else np.asarray(light, dtype=float).tobytes(),
        )

    def _static_frame_key(self, scene):
        """(viewport, clear colour) the current frame is painted with."""
        from real_time_manim.camera_state import get_viewport
        return (self._viewport_key(get_viewport()),
                getattr(self, "_clear_rgb", None))

    def _drop_static_layer(self):
        """Stop compositing the bake and paint every root again."""
        self._static_layer = None
        self._static_baked_ids = None
        self._static_key = None

    def _read_readback_bgra(self):
        """Read the just-presented frame as tight BGRA rows, or ``None``.

        The raw readback only sees a frame when it was requested *before* the
        tick that drew it (a presented swapchain image belongs to the
        presentation engine), which is why :meth:`bake_static_layer` arms
        ``request_readback`` first.
        """
        dll = self.dll
        get_size = getattr(dll, "Vulkan_GetReadbackSize", None)
        raw = getattr(dll, "SaveScreenshotRawBGRA", None)
        if get_size is None or raw is None:
            return None
        get_size.restype = ctypes.c_int
        get_size.argtypes = [ctypes.POINTER(ctypes.c_int),
                             ctypes.POINTER(ctypes.c_int)]
        w = ctypes.c_int(0)
        h = ctypes.c_int(0)
        if not get_size(ctypes.byref(w), ctypes.byref(h)):
            return None
        if w.value <= 0 or h.value <= 0:
            return None
        need = w.value * h.value * 4
        buf = (ctypes.c_ubyte * need)()
        out_size = ctypes.c_int(need)
        raw.restype = ctypes.c_int
        raw.argtypes = [ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int,
                        ctypes.POINTER(ctypes.c_int)]
        if not raw(buf, need, ctypes.byref(out_size)):
            return None
        if out_size.value != need:
            return None
        return w.value, h.value, buf

    def bake_static_layer(self, scene, static_ids):
        """Render the static roots once and keep the pixels as a texture.

        One extra draw + readback per play.  From then on :meth:`sync` samples
        this texture for those roots and only submits the moving ones, which
        is what ManimCE does with ``save_static_frame_data`` -- but as one
        ``AddImageQuad`` instead of ``static_mobjects`` every frame.

        Returns ``False`` (leaving no layer installed) when the DLL has no raw
        readback, the frame could not be drawn, or the bake is unusable.  The
        caller then just keeps the ordinary full paint.
        """
        self._drop_static_layer()
        if not static_ids:
            return False
        if self._camera_needs_raster(scene, getattr(scene, "camera", None)):
            return False
        # Paint ONLY the roots that will be baked, then read that frame back.
        self.sync(scene, only_ids=static_ids)
        self.request_readback()
        if not self.tick():
            self._drop_static_layer()
            return False
        got = self._read_readback_bgra()
        if got is None:
            self._drop_static_layer()
            return False
        width, height, bgra = got
        raw = np.frombuffer(bgra, dtype=np.uint8).reshape(height, width, 4)
        # BGRA -> RGBA.  The bake is already composited over the clear colour
        # and every source is opaque, so alpha is forced to 255: the quad is
        # blended with SRC_ALPHA, and a 0 alpha from an odd readback would
        # erase the whole layer.
        rgba = np.empty((height, width, 4), dtype=np.uint8)
        rgba[..., 0] = raw[..., 2]
        rgba[..., 1] = raw[..., 1]
        rgba[..., 2] = raw[..., 0]
        rgba[..., 3] = 255
        digest = int.from_bytes(hashlib.blake2b(rgba.tobytes(),
                                                digest_size=8).digest(),
                                "little")
        buf = (ctypes.c_ubyte * rgba.nbytes).from_buffer_copy(rgba.tobytes())
        self._static_layer = (digest, width, height, buf)
        self._static_baked_ids = set(static_ids)
        self._static_key = self._static_frame_key(scene)
        return True

    def _draw_static_layer(self, scene):
        """Composite the bake, or drop it if the frame no longer matches it."""
        layer = self._static_layer
        if layer is None:
            return
        if self._static_key != self._static_frame_key(scene):
            # The camera moved / the background changed after the bake: the
            # texture is now wrong for every static root, so go back to the
            # full paint instead of showing a stale picture.
            self._drop_static_layer()
            return
        digest, width, height, buf = layer
        quad = (ctypes.c_float * 8)(
            0.0, 0.0, float(self.win_w), 0.0,
            float(self.win_w), float(self.win_h), 0.0, float(self.win_h))
        self.dll.AddImageQuad(_STATIC_TOKEN, digest, buf, int(width),
                              int(height), quad, 1.0)
        self._diag_play_static = True

    @staticmethod
    def _scene_mesh_mobjects(scene):
        """Every :class:`MeshMobject` in the scene, in document order."""
        from real_time_manim.mesh_mobject import MeshMobject
        if MeshMobject._live_count <= 0:
            return []
        found = []
        seen = set()
        stack = (list(scene.mobjects)
                 + list(foreground_mobjects_of(scene)))[::-1]
        while stack:
            mob = stack.pop()
            mid = id(mob)
            if mid in seen:
                continue
            seen.add(mid)
            if isinstance(mob, MeshMobject):
                found.append(mob)
                continue
            stack.extend(reversed(getattr(mob, 'submobjects', ()) or ()))
        return found

    def sync(self, scene, angle=0.0, only_ids=None):
        # Leaf-kind predicates are asked by several passes in one frame
        # (``_paint_leaf_frame``, ``_try_nonoverlap_batch``, the direct walk);
        # PaintMixin's memo reads this dict, so every sync starts with an
        # empty classification cache.  See ``_memo_per_sync``.
        self._batch_ok_cache = {}
        #: Lazily resolved 2D-viewport check for the rounded-shape batches
        #: (one get_viewport() per sync instead of once per leaf).
        self._batch_flat_2d = None
        # Identity token for this sync: a leaf's cached kind is only valid while
        # the token it was stamped with is still the current one.  An object is
        # used rather than a counter because identity cannot be recycled.
        self._paint_serial = object()
        # The cached glyph-triangle buffers submitted last frame are read
        # during that frame's replay; once a new sync starts, they can go.
        self.__dict__.pop("_tri_keepalive", None)
        # Phase 5: publish this frame's camera viewport (None for a plain Camera,
        # so non-camera scenes keep the fixed default frame).
        from real_time_manim.camera_state import set_viewport_from_scene
        set_viewport_from_scene(scene)
        self.dll.ClearShapes()
        drop_run = getattr(self, '_face_run_drop', None)
        if drop_run is not None:
            # A run left behind by an aborted sync belongs to the previous
            # frame; never let it leak into the cleared command list.
            drop_run()
        self._publish_background_color(scene)
        # #85: the bake is the bottom layer -- before the mesh and every
        # moving root, exactly like CE's static_image blit.
        if only_ids is None:
            self._draw_static_layer(scene)

        # Optional depth-tested mesh batch.  It is submitted before the legacy
        # painter primitives (native draws mesh first), so a mesh can occlude
        # itself per pixel while 2D overlays still paint on top.  The static
        # bake pass (``only_ids``) must not include any mesh: the layer is kept
        # as pixels while the mesh is submitted live every frame, so baking it
        # would draw it twice and freeze a moving one in the image.
        mesh = getattr(self, "_mesh", None)
        if only_ids is None:
            scene_meshes = self._scene_mesh_mobjects(scene)
        else:
            scene_meshes = []
        if scene_meshes:
            # MeshMobject lives in the scene so normal transforms move it; the
            # frame still has one native mesh, so merge it with any explicit
            # win.set_mesh batch (identity-deduplicated).
            from real_time_manim.mesh import MeshGroup
            from real_time_manim.mesh_mobject import MeshMobject
            parts = []
            seen = set()

            def _add(part):
                if part is None or id(part) in seen:
                    return
                seen.add(id(part))
                parts.append(part)

            if isinstance(mesh, MeshGroup):
                for part in mesh.batches:
                    _add(part)
            else:
                _add(mesh)
            for mob in scene_meshes:
                _add(mob)
            resolved = [part.to_mesh_batch()
                        if isinstance(part, MeshMobject) else part
                        for part in parts]
            mesh = (resolved[0] if len(resolved) == 1
                    else MeshGroup(*resolved))
        if only_ids is None and mesh is not None:
            from real_time_manim.camera_state import get_viewport
            viewport = get_viewport()
            add_quads = getattr(self.dll, "AddQuadMesh", None)
            submit_quads = getattr(mesh, "submit_quads_native", None)
            quad_vcount = 0
            if add_quads is not None and submit_quads is not None:
                try:
                    quad_vcount = int(submit_quads(
                        add_quads, viewport, self.win_w, self.win_h) or 0)
                except Exception:
                    quad_vcount = 0
            add_indexed = getattr(self.dll, "AddMeshIndexed", None)
            build_indexed = getattr(mesh, "build_indexed_vertices", None)
            add_lit = getattr(self.dll, "AddMeshIndexedLit", None)
            build_lit = getattr(mesh, "build_indexed_lit_vertices", None)
            built_lit = None
            if not quad_vcount and add_lit is not None and build_lit is not None:
                built_lit = build_lit(viewport, self.win_w, self.win_h)
            if quad_vcount:
                self._diag_play_mesh = max(
                    self._diag_play_mesh, quad_vcount)
            elif built_lit is not None:
                vcount, verts, icount, indices = built_lit
                self._apply_mesh_light(viewport)
                add_lit.argtypes = [
                    ctypes.c_int,
                    ctypes.POINTER(ctypes.c_float),
                    ctypes.c_int,
                    ctypes.POINTER(ctypes.c_uint),
                ]
                add_lit.restype = None
                add_lit(
                    int(vcount),
                    verts.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    int(icount),
                    indices.ctypes.data_as(ctypes.POINTER(ctypes.c_uint)),
                )
                self._diag_play_mesh = max(
                    self._diag_play_mesh, int(vcount))
            else:
                built_idx = None
                if add_indexed is not None and build_indexed is not None:
                    built_idx = build_indexed(
                        viewport, self.win_w, self.win_h)
                if built_idx is not None:
                    vcount, verts, icount, indices = built_idx
                    add_indexed.argtypes = [
                        ctypes.c_int,
                        ctypes.POINTER(ctypes.c_float),
                        ctypes.c_int,
                        ctypes.POINTER(ctypes.c_uint),
                    ]
                    add_indexed.restype = None
                    add_indexed(
                        int(vcount),
                        verts.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                        int(icount),
                        indices.ctypes.data_as(ctypes.POINTER(ctypes.c_uint)),
                    )
                    self._diag_play_mesh = max(
                        self._diag_play_mesh, int(vcount))
                else:
                    built = mesh.build_vertices(viewport, self.win_w,
                                                self.win_h)
                    if built is not None:
                        count, vertices = built
                        add_mesh = self.dll.AddMesh
                        add_mesh.argtypes = [
                            ctypes.c_int,
                            ctypes.POINTER(ctypes.c_float),
                        ]
                        add_mesh.restype = None
                        add_mesh(int(count), vertices)
                        self._diag_play_mesh = max(
                            self._diag_play_mesh, int(count))
        # Phase 5.4: a custom camera's frame comes back as pixels, not geometry.
        if self._rasterise_custom_camera(scene):
            return
        skip_ids = getattr(self, '_skip_mob_ids', None)
        # CE's render list is ``list_update(scene.mobjects,
        # scene.foreground_mobjects)``: a foreground mobject is removed from
        # its old slot and appended, so it paints last.  Concatenating the two
        # lists without ``list_update`` left duplicates at their old position.
        roots = list_update(list(scene.mobjects),
                            list(foreground_mobjects_of(scene)))
        # Camera-image prefix capture replays the roots that precede the image
        # in CE's document order.  Keep that full list before the static-bake
        # filter removes roots from this frame's paint list: otherwise a moving
        # ImageMobjectFromCamera sees an empty prefix and renders black while
        # the static roots are baked (report E20).
        scene_roots = list(roots)
        if only_ids is not None:
            # Static bake pass: paint just the roots being captured.
            roots = [r for r in roots if id(r) in only_ids]
        elif self._static_baked_ids:
            # Every baked root is already in the static image.  The bake is
            # only ever installed for roots whose whole family is disjoint
            # from the moving ones, so dropping them here leaves every moving
            # family intact (see play._static_root_ids).
            roots = [r for r in roots if id(r) not in self._static_baked_ids]

        # The GPU dense-Surface batch is submitted before the legacy painter
        # (native draws the mesh first, 2D overlays on top).  Resolve it before
        # the family walks below so the Surface's thousands of faces are not
        # traversed for last_owner / z_index scans that the mesh path skips.
        from real_time_manim.camera_state import get_viewport
        viewport = get_viewport()
        is_3d = (viewport is not None
                 and getattr(viewport, "rotation", None) is not None)
        # manim's ThreeDCamera leaves fixed-in-frame mobjects unprojected, so
        # a 3D scene's title/caption stays put instead of rotating away.
        fixed_ids = set()
        cam = getattr(scene, "camera", None)
        for fixed in getattr(cam, "fixed_in_frame_mobjects", ()) or ():
            fixed_ids.add(id(fixed))
        auto_ids = set()
        if only_ids is None and is_3d and mesh is None:
            from real_time_manim.window import fast_surface
            fast_root = fast_surface.collect_root(
                roots, fixed_ids, skip_ids)
            if fast_root is not None:
                fast_data = None
                count = 0
                try:
                    fast_data = fast_root.__dict__.get("_rtm_fast_surface")
                    if fast_data is None:
                        fast_data = fast_surface._surface_data(
                            fast_root, fast_root.list_of_faces)
                    native_surf = getattr(self.dll, "AddSurfaceMesh", None)
                    submitted = 0
                    if native_surf is not None:
                        submitted = fast_surface.submit_native(
                            native_surf, fast_root, fast_data, viewport,
                            self.win_w, self.win_h)
                    if submitted:
                        count = int(submitted)
                    else:
                        built = fast_surface.build_vertices(
                            fast_root, fast_data, viewport, self.win_w,
                            self.win_h)
                        if built is not None:
                            count, vertices = built
                            add_mesh = self.dll.AddMesh
                            add_mesh.argtypes = [
                                ctypes.c_int,
                                ctypes.POINTER(ctypes.c_float),
                            ]
                            add_mesh.restype = None
                            add_mesh(
                                int(count),
                                vertices.ctypes.data_as(
                                    ctypes.POINTER(ctypes.c_float)),
                            )
                        else:
                            count = 0
                except Exception:
                    count = 0
                if count > 0 and fast_data is not None:
                    self._diag_play_mesh = max(
                        self._diag_play_mesh, int(count))
                    auto_ids = {id(fast_root)}
                    if os.environ.get("RTM_FAST_SURFACE_DEBUG"):
                        print("[fast-surface] faces=%d verts=%d"
                              % (fast_data.face_count, count), flush=True)

        # CE flattens every root family and then calls
        # ``remove_list_redundancies``, which keeps the LAST occurrence.  A
        # shared child (or a root also nested in another root) therefore
        # belongs to the last root that reaches it, not the first.
        last_owner = {}
        for _i, _r in enumerate(roots):
            stack = [_r]
            while stack:
                cur = stack.pop()
                last_owner[id(cur)] = _i
                if id(cur) in auto_ids:
                    # The mesh path owns the whole Surface family.
                    continue
                subs = cur.__dict__.get('submobjects')
                if subs:
                    stack.extend(subs)

        # A root whose id appears later (as a child of another root or a
        # duplicate list entry) is painted at that later occurrence, not here.
        descendant_roots = {
            id(_r) for _i, _r in enumerate(roots)
            if last_owner.get(id(_r), _i) != _i
        }
        # ``MovingCamera.frame`` is *not* special-cased here: in CE it is an
        # ordinary mobject that only shows up when the scene explicitly adds
        # it (its default frame has zero stroke/fill, so nothing is painted),
        # and an explicitly added, visible frame *is* drawn.  RTM used to skip
        # it outright, which made ``self.add(self.camera.frame)`` a no-op
        # compared with CE; only do that for frames that are not scene
        # content, i.e. never add it implicitly -- see the sync() caller.
        # Same-font Text roots on one visual line that need baseline alignment.
        # Once every visible Text root has cached its baseline verdict, the
        # row scan cannot change any of them -- skip the family walk.
        need_rows = bool(skip_ids)
        if not need_rows:
            for _m in scene.mobjects:
                if (type(_m).__name__ == 'Text'
                        and '_baseline_dy' not in _m.__dict__):
                    need_rows = True
                    break
        self._row_text_ids = (self._text_row_ids(scene, skip_ids or set())
                              if need_rows else set())
        cam_images = self._camera_image_prefixes(cam, roots)
        scene_pos = ({id(m): i for i, m in enumerate(scene_roots)}
                     if cam_images else {})
        # Experimental automatic depth path: opaque, flat-shaded Surface roots
        # go through the native depth buffer while their manim code stays
        # untouched.  Opt-in only (RTM_AUTO_DEPTH=1) and only when the whole
        # frame is eligible -- see window/depth_mesh.py.
        if only_ids is None and not auto_ids and is_3d and mesh is None:
            from real_time_manim.window import depth_mesh
            depth_mesh.warn_dense_surface(roots, scene)
            if depth_mesh.enabled():
                eligible = depth_mesh.collect_roots(roots, fixed_ids)
                if eligible:
                    built = depth_mesh.build_vertices(
                        eligible, viewport, self.win_w, self.win_h)
                    if built is not None:
                        count, vertices = built
                        add_mesh = self.dll.AddMesh
                        add_mesh.argtypes = [
                            ctypes.c_int,
                            ctypes.POINTER(ctypes.c_float),
                        ]
                        add_mesh.restype = None
                        add_mesh(
                            int(count),
                            vertices.ctypes.data_as(
                                ctypes.POINTER(ctypes.c_float)),
                        )
                        self._diag_play_mesh = max(
                            self._diag_play_mesh, int(count))
                        auto_ids = {id(root) for root in eligible}
                        if os.environ.get("RTM_AUTO_DEPTH_DEBUG"):
                            print("[auto-depth] roots=%d verts=%d"
                                  % (len(eligible), count), flush=True)

        # ``Camera(use_z_index=False)`` turns CE's z sort off too.
        z_mode = (bool(getattr(cam, "use_z_index", True))
                  and scan_z_index(roots, auto_ids))
        # A root that is also somebody's child paints inside that container, so
        # list order stops being paint order for it (see ``family_index``).
        overlap = any(id(m) in descendant_roots for m in roots)
        walk = is_3d or z_mode or overlap
        # The map costs one dict entry per family member, and it is only ever
        # needed when list order and paint order can differ -- i.e. when a root
        # is also somebody's child.  Otherwise the walk order *is* CE's family
        # order (no member is reachable from two roots), so the queue falls
        # back to the visit sequence and skips the build entirely.
        index = family_index(roots) if overlap else {}
        # No 3D camera, no z_index and no shared member means document order
        # already IS CE's paint order.  Painting straight through skips the
        # per-root depth key, tuple, sort and lambda of the queue; with 10k
        # leaves that fixed cost was a measurable slice of the frame.
        direct = not walk
        queue = (None if direct
                 else _PaintQueue(viewport, index, z_mode, owner=self))
        saved_queue = getattr(self, "_paint_queue", None)
        self._paint_queue = None if direct else queue
        batch_until = 0
        mixed_types = len({type(m) for m in roots}) > 1
        if (direct and mixed_types and angle == 0.0 and not skip_ids
                and not auto_ids and not cam_images and not fixed_ids
                and not overlap
                and all(last_owner.get(id(m), i) == i
                        for i, m in enumerate(roots))):
            if self._paint_leaf_frame(roots) or self._try_nonoverlap_batch(roots):
                roots = []
        # One vectorised shading pass for roots made of shaded faces (a
        # Surface is thousands of 16-point cells).  The per-face scalar path
        # remains the fallback for every other root.
        shade_gen = next_shade_generation()
        face_ok = getattr(self, '_batch_face_ok', None)
        for root in roots:
            if id(root) in auto_ids:
                continue
            subs = getattr(root, 'submobjects', None)
            if (face_ok is not None and subs and len(subs) >= 8
                    and face_ok(subs[0])):
                # The face run resolves every stop in one batch itself; the
                # per-root precompute here would only be thrown away.
                continue
            precompute_face_shading(root, shade_gen)
        try:
            for idx, mob in enumerate(roots):
                if direct and idx < batch_until:
                    continue
                if (skip_ids and id(mob) in skip_ids) or id(mob) in auto_ids:
                    continue
                # This occurrence lost to a later one; do not paint it here.
                if last_owner.get(id(mob), idx) != idx:
                    continue
                # A leaf root owns only itself; the family walk (and the set
                # built from it) is pure overhead for the 800 circles a dense
                # frame paints.  `_send`/`_root_paint` treat None like an empty
                # set.
                if mob.submobjects:
                    skip_family = None
                    stack = [mob]
                    while stack:
                        cur = stack.pop()
                        nid = id(cur)
                        if last_owner.get(nid, idx) != idx:
                            if skip_family is None:
                                skip_family = set()
                            skip_family.add(nid)
                        subs = cur.__dict__.get('submobjects')
                        if subs:
                            stack.extend(subs)
                else:
                    skip_family = None
                if direct:
                    circle_run = self._circle_run_from(
                        roots, idx, last_owner, skip_ids, auto_ids,
                        cam_images, fixed_ids)
                    if circle_run is not None:
                        run, j = circle_run
                        self._send_circle_batch(run)
                        batch_until = j
                        continue
                    leaf_kind = self._leaf_kind(mob)
                    send = (self._send_line_batch, self._send_circle_batch,
                            self._send_quad_batch, self._send_dot_batch,
                            self._send_square_batch,
                            self._send_arrow_batch)[leaf_kind]                         if leaf_kind >= 0 else None
                    if send is not None:
                        j = idx
                        run = []
                        while j < len(roots):
                            cand = roots[j]
                            if ((skip_ids and id(cand) in skip_ids)
                                    or id(cand) in auto_ids
                                    or last_owner.get(id(cand), j) != j
                                    or j in cam_images
                                    or id(cand) in fixed_ids
                                    or self._leaf_kind(cand) != leaf_kind):
                                break
                            run.append(cand)
                            j += 1
                        if len(run) >= 4:
                            send(run)
                            batch_until = j
                            continue
                    if (skip_family or idx in cam_images
                            or id(mob) in fixed_ids or not mob.submobjects):
                        self._root_paint(cam, roots, idx, mob, angle,
                                         fixed_ids, cam_images,
                                         skip_family,
                                         prefix_roots=scene_roots,
                                         prefix_idx=scene_pos.get(id(mob), idx))()
                    else:
                        self._paint_root_cached(cam, roots, idx, mob, angle,
                                                fixed_ids, cam_images,
                                                skip_family,
                                                prefix_roots=scene_roots,
                                                prefix_idx=scene_pos.get(id(mob), idx))
                    continue
                if walk and idx not in cam_images and id(mob) not in fixed_ids:
                    self._skip_family_ids = skip_family
                    try:
                        self._send(mob, angle, parent_alpha=1.0)
                    finally:
                        self._skip_family_ids = None
                    continue
                queue.add(
                    depth_key(mob, viewport),
                    self._root_paint(cam, roots, idx, mob, angle, fixed_ids,
                                     cam_images, skip_family,
                                     prefix_roots=scene_roots,
                                     prefix_idx=scene_pos.get(id(mob), idx)),
                    mob,
                )
        finally:
            self._paint_queue = saved_queue
        if queue is not None:
            queue.flush()
        flush_run = getattr(self, '_face_run_flush', None)
        if flush_run is not None:
            flush_run()



def _resolve_native_library():
    """Locate the bundled/dev native library (shared by MLWindow and preload)."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if sys.platform == "darwin":
        candidates = [
            os.path.join(base_dir, "vulkan_core.dylib"),
            os.path.normpath(os.path.join(base_dir, "..", "dist", "release", "vulkan_core.dylib")),
            os.path.normpath(os.path.join(base_dir, "..", "dist", "debug", "vulkan_core.dylib")),
        ]
        lib_kind = "vulkan_core.dylib"
        build_hint = "native/build_mac.sh (requires Vulkan SDK + MoltenVK)"
    elif sys.platform == "win32":
        candidates = [
            os.path.join(base_dir, "vulkan_core.dll"),
            os.path.normpath(os.path.join(base_dir, "..", "dist", "release", "vulkan_core.dll")),
            os.path.normpath(os.path.join(base_dir, "..", "dist", "debug", "vulkan_core.dll")),
        ]
        lib_kind = "vulkan_core.dll"
        build_hint = "native/build.ps1 (requires Vulkan SDK + MinGW-w64)"
    elif sys.platform.startswith("linux"):
        candidates = [
            os.path.join(base_dir, "vulkan_core.so"),
            os.path.normpath(os.path.join(base_dir, "..", "dist", "release", "vulkan_core.so")),
            os.path.normpath(os.path.join(base_dir, "..", "dist", "debug", "vulkan_core.so")),
        ]
        lib_kind = "vulkan_core.so"
        build_hint = "native/build_linux.sh (requires libvulkan-dev + libxcb1-dev)"
    else:
        raise RuntimeError(
            "real-time-manim ships native Vulkan backends for Windows, "
            "macOS and Linux (X11); %r is not supported. Run on one of "
            "those, or build a native backend for this platform and place "
            "it next to real_time_manim/." % sys.platform
        )
    dll_path = next((p for p in candidates if os.path.exists(p)), None)
    if dll_path is not None and dll_path == candidates[0]:
        dist_build = next((p for p in candidates[1:] if os.path.exists(p)), None)
        if (dist_build is not None
                and os.path.getmtime(dist_build) > os.path.getmtime(dll_path)):
            dll_path = dist_build
    if dll_path is None:
        raise FileNotFoundError(
            f"{lib_kind} not found. If running from source, build it with {build_hint}."
        )
    return dll_path


def preload_gpu_driver():
    """Warm the Vulkan loader/ICD at import time on Windows.

    ManimGL imports its OpenGL binding (and driver) before a benchmark timer
    starts; the fair timing boundary excludes module import for every engine.
    Do the equivalent Vulkan loader warm-up once when the renderer modules are
    imported, so the first MLWindow does not pay the ~0.1 s ICD load inside
    scene construction.  Opt out with RTM_PRELOAD=0.
    """
    if sys.platform != "win32":
        return
    if os.environ.get("RTM_PRELOAD", "1").strip().lower() in (
            "0", "false", "no", "off"):
        return
    try:
        dll_path = _resolve_native_library()
        dll = ctypes.CDLL(dll_path)
        fn = getattr(dll, "Vulkan_Preload", None)
        if fn is not None:
            fn.restype = None
            fn.argtypes = []
            fn()
    except Exception:
        pass


preload_gpu_driver()
