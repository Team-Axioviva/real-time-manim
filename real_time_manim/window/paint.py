"""Turning mobjects into native draw calls.

`_send_impl` is the dispatcher: it picks a sender per mobject kind,
handles transform/fade channels and recurses through the family."""

import ctypes
import math

import numpy as np
from manim import (
    Square, Circle, Line, Rectangle, Polygon, Polygram,
    Arrow, Dot, DashedLine,
    Arc, Ellipse, Point, Text, VGroup, Group, VMobject
)
from manim.mobject.types.image_mobject import AbstractImageMobject
from manim.mobject.types.point_cloud_mobject import PMobject

from real_time_manim.animations import (
    get_anim_opacity,
    get_anim_rotation,
)
from real_time_manim.camera_state import (
    fixed_orientation_viewport,
    get_viewport,
    set_viewport,
)
from manim.mobject.text.tex_mobject import MathTexPart

from real_time_manim.render.shapes.stroke import add_line_strip
from real_time_manim.render.util import (alpha_max, affine_frame_map, fill_gradient_stops,
                                         get_fill_rgb_raw, get_stroke_w,
                                         path_center, path_extent,
                                         shade_face_corners)
from real_time_manim.window.paint_order import (
    NATIVE_MAX_POLYGON_VERTS,
    container_subs,
    depth_key,
    depth_order,
    lend_grow,
    release_grow,
    split_mixed_depth,
    split_mixed_z,
)

#: numpy dtype -> ctypes element, for the batched senders' pointer arguments.
_CTYPES = {
    np.float32: ctypes.c_float,
    np.int32: ctypes.c_int,
    np.uint8: ctypes.c_ubyte,
}


def _gradient_flat_shape(mob):
    """True for a Square/Rectangle/Circle/Ellipse whose fill is a ramp.

    Those four kinds take dedicated senders that hand native ONE fill colour,
    so a multi-row ``fill_rgbas`` (``set_sheen``, ``set_color((A, B))``,
    ``Axes.get_area``'s band) was painted flat.  CE paints a linear gradient
    across ``get_gradient_start_and_end_points()``; route these shapes through
    ``_send_vmobject``, whose ``shaded_fill_gradient`` already builds the
    two-stop native gradient.
    """
    if not isinstance(mob, (Square, Rectangle, Circle, Ellipse)):
        return False
    try:
        return fill_gradient_stops(mob) is not None
    except Exception:
        return False


def _replay_arg(arg):
    """Snapshot a native argument so a reused scratch buffer cannot alias it.

    Several senders allocate ONE ctypes array and rewrite it for every loop
    iteration (``_emit_stroke_bevel``: one 4-float ``edge`` per stroke layer,
    fed to ``AddLineStrip`` once per polygon edge).  Live painting is fine --
    the native call reads the array immediately -- but the replay cache keeps
    the call arguments for later frames, and they all point at that one array:
    after the loop it holds the LAST edge, so replaying a modelled 3D Cube drew
    the same edge four times and dropped every other outline segment (the
    promo's "3D / SPATIAL SCENES" hold, RTM 2.0.7/2.0.8).
    """
    if isinstance(arg, ctypes.Array):
        try:
            return type(arg).from_buffer_copy(arg)
        except Exception:                       # exotic array type
            return arg
    return arg


class _ReplayDLL:
    """Records native calls made by one leaf so a static frame can replay them."""

    __slots__ = ("real", "calls")

    def __init__(self, real):
        self.real = real
        self.calls = []

    def __getattr__(self, name):
        real = self.real
        calls = self.calls
        fn = getattr(real, name)

        def call(*args):
            calls.append((fn, tuple(_replay_arg(a) for a in args)))
            return fn(*args)

        return call


def _fill_rgb_i(mob):
    """``get_fill_rgb_raw`` without the compatibility-method round trip.

    The batch senders colour every mobject every frame; ``get_fill_rgb_raw``
    goes through manim's ``get_fill_rgbas()`` (which just returns the array)
    before falling back to the stroke.  Reading the array straight from
    ``__dict__`` is ~7x cheaper (measured: 1.3 ms -> 0.2 ms for 800 circles)
    and is the same value for every shape the batch accepts.
    """
    frgbas = mob.__dict__.get('fill_rgbas')
    if frgbas is not None and len(frgbas):
        rgba = frgbas[0]
        return (int(float(rgba[0]) * 255), int(float(rgba[1]) * 255),
                int(float(rgba[2]) * 255))
    return get_fill_rgb_raw(mob)


def _stroke_w_fast(mob):
    """``get_stroke_w`` for a plain numeric width (the common case)."""
    sw = mob.__dict__.get('stroke_width')
    if isinstance(sw, (int, float)):
        return float(sw)
    return get_stroke_w(mob)


def _memo_per_sync(check):
    """Cache one leaf-kind predicate for the duration of a single ``sync``.

    ``_paint_leaf_frame``, ``_try_nonoverlap_batch`` and the direct walk each
    ask the same question about every root, so a dense frame used to pay the
    numpy work three to six times per mobject (800 circles: ~15 ms of a 43 ms
    frame in ``_send_circle_batch``'s eligibility checks alone).  None of
    those passes mutates a mobject, and they all run inside one ``sync``, so
    the answer cannot change between them; ``CoreMixin.sync`` installs a fresh
    dict and every ``sync`` starts clean.  Outside ``sync`` the decorator is a
    plain call -- there is no cache to go stale.
    """
    name = check.__name__

    def _cached(self, mob):
        cache = self.__dict__.get('_batch_ok_cache')
        if cache is None:
            return check(self, mob)
        key = (name, id(mob))
        try:
            return cache[key]
        except KeyError:
            value = cache[key] = check(self, mob)
            return value

    _cached.__name__ = name
    _cached.__doc__ = check.__doc__
    return _cached


class PaintMixin:

    # Leaf kinds, in the order `_try_nonoverlap_batch` / the core run batcher
    # probe them.  One memoised `_leaf_kind` call replaces the six predicate
    # calls each leaf used to pay per frame (800 leaves x 6 = 4800 `_cached`
    # lookups, ~4 ms of a dense frame).
    _LEAF_CHECKS = ("_batch_line_ok", "_batch_circle_ok", "_batch_quad_ok",
                    "_batch_dot_ok", "_batch_square_ok", "_batch_arrow_ok")

    def _leaf_kind(self, mob):
        """0 line / 1 circle / 2 quad / 3 dot / 4 square / 5 arrow, -1 none.

        Asked twice per leaf per frame by the batching walk (the current root
        and every run candidate), so the answer is stamped on the mobject with
        this sync's token: a dict lookup and an identity compare instead of the
        tuple-keyed memo in `_batch_ok_cache`, which was ~0.7 us a call (1.1 ms
        of an 800-circle frame).  Nothing in one sync can change the answer --
        the predicates are pure -- and a new sync stamps a new token.
        """
        serial = self.__dict__.get('_paint_serial')
        d = mob.__dict__
        if serial is not None:
            cached = d.get('_rtm_leaf_kind')
            if cached is not None and cached[0] is serial:
                return cached[1]
        # Exact-type dispatch for the common leaf classes: a dense scene
        # paints hundreds of Circles/Squares, and probing the other five
        # predicates (each a memoised function call) is pure overhead for an
        # object whose exact type already names its batch kind.
        t = type(mob)
        if t is Circle:
            kind = 1 if self._batch_circle_ok(mob) else -1
        elif t is Line:
            kind = 0 if self._batch_line_ok(mob) else -1
        elif t is Square or t is Rectangle:
            kind = 4 if self._batch_square_ok(mob) else -1
        elif t is Dot:
            kind = 3 if self._batch_dot_ok(mob) else -1
        elif t is Arrow:
            kind = 5 if self._batch_arrow_ok(mob) else -1
        elif t is Text:
            kind = -1
        else:
            kind = -1
            for i, name in enumerate(self._LEAF_CHECKS):
                if getattr(self, name)(mob):
                    kind = i
                    break
        if serial is not None:
            d['_rtm_leaf_kind'] = (serial, kind)
        return kind


    #: Cap on glyphs collected per root (one native call).  A text root is a
    #: word or a line, so a few hundred entries covers it; the cap only bounds
    #: the pointer/colour arrays.
    _GLYPH_RUN_MAX = 1024

    def _glyph_run_begin(self):
        """Start collecting fill-only bezier paths for one painted root."""
        self.__dict__.pop("_glyph_run_fast", None)
        if getattr(self, "_add_bezier_run", None) is None:
            return
        dll = getattr(self, "dll", None)
        if dll is not getattr(self, "_native_dll", None):
            # A swapped-in DLL (the replay cache's recorder, a test recorder)
            # must see the per-glyph calls, not one batched one.
            return
        self._glyph_run = []

    def _glyph_run_add(self, pts, n, scale, ax, ay, offx, offy, bdy,
                       fill_rows, stroke_rows, alpha):
        """Collect one glyph; False means "emit it now instead"."""
        run = self.__dict__.get("_glyph_run")
        if run is None or len(run) >= self._GLYPH_RUN_MAX:
            return False
        if self.__dict__.get("_glyph_run_fast"):
            # A fast text pack is already queued for this root; returning
            # False lets the slow path flush it before emitting this glyph.
            return False
        if isinstance(self.dll, _ReplayDLL):
            # A static root records its native calls once and replays them, and
            # the recorded arguments keep the arrays themselves -- but a batched
            # call only carries POINTERS to per-glyph buffers that die with the
            # frame.  Record the plain per-glyph calls instead.
            return False
        run.append((pts, n, scale, ax, ay, offx, offy, bdy,
                    fill_rows, stroke_rows, alpha))
        return True

    def _emit_glyph_pack_arrays(self, packed_fn, fast):
        """Call AddBezierRunPacked with the arrays the text fast path built."""
        (pts_arr, counts_arr, fill_arr, stroke_arr, alpha_arr,
         scale, ax, ay, offx, offy, bdy) = fast
        dp = ctypes.POINTER(ctypes.c_double)
        ip = ctypes.POINTER(ctypes.c_int)
        fp = ctypes.POINTER(ctypes.c_float)
        packed_fn(int(counts_arr.shape[0]),
                  pts_arr.ctypes.data_as(dp),
                  counts_arr.ctypes.data_as(ip),
                  float(scale), float(ax), float(ay),
                  float(offx), float(offy), float(bdy),
                  fill_arr.ctypes.data_as(dp),
                  stroke_arr.ctypes.data_as(dp),
                  alpha_arr.ctypes.data_as(fp))

    def _glyph_run_end_packed(self, packed_fn, run):
        """One contiguous native call for a run of plain glyph fills.

        Mirrors AddBezierRun's per-glyph colour resolution and projection in
        native code (AddBezierRunPacked) while avoiding the per-glyph ctypes
        pointer arrays/casts that used to cost ~4 ms/frame on a 10-Text scene.
        Entries reaching a glyph run have already passed `_plain_rgba` and the
        dtype/contiguity checks in `_try_batch_projected` or
        `_send_text_glyphs_fast`; any surprising shape still falls back to the
        legacy AddBezierRun path via the exception guard in `_glyph_run_end`.
        """
        pts_list = []
        counts_list = []
        fill_list = []
        stroke_list = []
        alpha_list = []
        common = None
        try:
            for (pts, n, sc, ax, ay, dx, dy, by,
                    fill_rows, stroke_rows, al) in run:
                if n < 8:
                    continue
                if n > 4096:
                    n = 4096
                if common is None:
                    common = (sc, ax, ay, dx, dy, by)
                elif common != (sc, ax, ay, dx, dy, by):
                    return False
                pts_list.append(pts if len(pts) == n else pts[:n])
                counts_list.append(n)
                nf = len(fill_rows)
                if nf == 1:
                    frow = fill_rows[0]
                    fill_list.append((frow[0], frow[1], frow[2], frow[3]))
                elif nf > 1:
                    fr = fg = fb = 0.0
                    fa = 0.0
                    for k in range(nf):
                        frow = fill_rows[k]
                        fr += float(frow[0])
                        fg += float(frow[1])
                        fb += float(frow[2])
                        if float(frow[3]) > fa:
                            fa = float(frow[3])
                    fill_list.append((fr / nf, fg / nf, fb / nf, fa))
                else:
                    # Old C skips a glyph with zero fill rows entirely.
                    pts_list.pop()
                    counts_list.pop()
                    continue
                if len(stroke_rows):
                    srow = stroke_rows[0]
                    stroke_list.append((srow[0], srow[1], srow[2]))
                else:
                    fr0, fg0, fb0 = fill_list[-1][:3]
                    stroke_list.append((fr0, fg0, fb0))
                alpha_list.append(al)
            if not pts_list:
                return True
            if len(pts_list) == 1:
                pts_arr = np.ascontiguousarray(pts_list[0], dtype=np.float64)
            else:
                pts_arr = np.concatenate(pts_list, axis=0)
            counts_arr = np.asarray(counts_list, dtype=np.int32)
            fill_arr = np.asarray(fill_list, dtype=np.float64).reshape(-1, 4)
            stroke_arr = np.asarray(stroke_list,
                                    dtype=np.float64).reshape(-1, 3)
            alpha_arr = np.asarray(alpha_list, dtype=np.float32)
            dp = ctypes.POINTER(ctypes.c_double)
            ip = ctypes.POINTER(ctypes.c_int)
            fp = ctypes.POINTER(ctypes.c_float)
            sc, ax, ay, dx, dy, by = common
            packed_fn(len(counts_list),
                      pts_arr.ctypes.data_as(dp),
                      counts_arr.ctypes.data_as(ip),
                      float(sc), float(ax), float(ay),
                      float(dx), float(dy), float(by),
                      fill_arr.ctypes.data_as(dp),
                      stroke_arr.ctypes.data_as(dp),
                      alpha_arr.ctypes.data_as(fp))
            return True
        except Exception:
            return False

    def _glyph_run_end(self):
        """Emit everything collected for this root, in the original order."""
        run = self.__dict__.pop("_glyph_run", None)
        fast = self.__dict__.pop("_glyph_run_fast", None)
        if fast and not run:
            packed_fn = getattr(self, "_add_bezier_run_packed", None)
            if packed_fn is not None and not isinstance(self.dll, _ReplayDLL):
                for pack in fast:
                    self._emit_glyph_pack_arrays(packed_fn, pack)
                return
        if not run:
            return
        packed_fn = getattr(self, "_add_bezier_run_packed", None)
        if packed_fn is not None and not isinstance(self.dll, _ReplayDLL):
            try:
                if self._glyph_run_end_packed(packed_fn, run):
                    return
            except Exception:
                pass
        count = len(run)
        pts_p = (ctypes.c_void_p * count)()
        counts = (ctypes.c_int * count)()
        scale = (ctypes.c_float * count)()
        ox = (ctypes.c_float * count)()
        oy = (ctypes.c_float * count)()
        offx = (ctypes.c_float * count)()
        offy = (ctypes.c_float * count)()
        bdy = (ctypes.c_float * count)()
        # `platform.h` declares these two as `const double *const *`, and the
        # binding matches it.  The addresses come from numpy (`data` is a
        # void*), so build them as `double*` arrays and let ctypes keep the
        # type honest -- a `c_void_p` array raises ArgumentError against a
        # `POINTER(POINTER(c_double))` signature (issue found when the
        # binding test started running).
        frow = (ctypes.POINTER(ctypes.c_double) * count)()
        fn = (ctypes.c_int * count)()
        srow = (ctypes.POINTER(ctypes.c_double) * count)()
        sn = (ctypes.c_int * count)()
        alphas = (ctypes.c_float * count)()
        for i, (pts, n, sc, ax, ay, dx, dy, by,
                fill_rows, stroke_rows, al) in enumerate(run):
            pts_p[i] = pts.ctypes.data
            counts[i] = n
            scale[i] = sc
            ox[i] = ax
            oy[i] = ay
            offx[i] = dx
            offy[i] = dy
            bdy[i] = by
            frow[i] = ctypes.cast(fill_rows.ctypes.data,
                                  ctypes.POINTER(ctypes.c_double))
            fn[i] = len(fill_rows)
            srow[i] = (ctypes.cast(stroke_rows.ctypes.data,
                                   ctypes.POINTER(ctypes.c_double))
                       if len(stroke_rows) else
                       ctypes.POINTER(ctypes.c_double)())
            sn[i] = len(stroke_rows)
            alphas[i] = al
        self._add_bezier_run(count, pts_p, counts, scale, ox, oy, offx, offy,
                             bdy, frow, fn, srow, sn, alphas)

    def _root_paint(self, cam, roots, idx, mob, angle, fixed_ids, cam_images,
                    skip_family=None, prefix_roots=None, prefix_idx=None):
        """The whole-root paint as one deferred unit (see ``_PaintQueue``)."""
        from real_time_manim.camera_state import (
            set_viewport, get_viewport, Viewport, DEFAULT_FRAME_HEIGHT)

        def paint():
            # Members whose last occurrence is in a later root are skipped
            # here, exactly like CE's remove_list_redundancies.
            self._skip_family_ids = skip_family
            # Glyph fills of this root are collected and emitted as one native
            # call; the order inside the root is the collection order, and the
            # flush happens before the next root paints.
            self._glyph_run_begin()
            try:
                if idx in cam_images:
                    # An image that reads the camera's array only shows what was
                    # already drawn into it (report R10-5).  When the static
                    # layer removed baked roots from `roots`, `prefix_roots` /
                    # `prefix_idx` recover their document-order positions
                    # (report E20).
                    _pr = roots if prefix_roots is None else prefix_roots
                    _pi = idx if prefix_idx is None else prefix_idx
                    self._rasterise_camera_prefix(cam, _pr, _pi)
                if id(mob) in fixed_ids:
                    # Parked `shade_in_3d` faces were projected with the frame
                    # viewport; flush them before the unrotated fixed-in-frame
                    # swap below, or a pending Surface's faces are projected
                    # flat (Cone/Sphere/Torus without a Cube in the scene).
                    flush_run = getattr(self, '_face_run_flush', None)
                    if flush_run is not None:
                        flush_run()
                    saved = get_viewport()
                    set_viewport(Viewport((0.0, 0.0), DEFAULT_FRAME_HEIGHT))
                    try:
                        self._send(mob, angle, parent_alpha=1.0)
                    finally:
                        set_viewport(saved)
                else:
                    self._send(mob, angle, parent_alpha=1.0)
            finally:
                self._skip_family_ids = None
                self._glyph_run_end()

        return paint

    @staticmethod
    def _leaf_state(mob, a, w, h, rot, parent_offset):
        """Everything that can change a plain VMobject's native calls."""
        pts = mob.points
        frgbas = mob.__dict__.get('fill_rgbas')
        srgbas = mob.__dict__.get('stroke_rgbas')
        prgbas = mob.__dict__.get('rgbas')
        sw = mob.__dict__.get('stroke_width')
        if isinstance(sw, (int, float)):
            swk = float(sw)
        else:
            try:
                swk = np.asarray(sw).tobytes()
            except Exception:
                swk = repr(sw)
        vp = get_viewport()
        gp = mob.__dict__.get('_grow_point')
        try:
            black_fill = (frgbas is None or len(frgbas) == 0
                          or not np.any(frgbas[:, :3]))
        except Exception:
            black_fill = True
        color_key = (id(mob.__dict__.get('color')) if black_fill else None)
        if vp is None:
            vp_key = None
        else:
            rot_key = (None if vp.rotation is None
                       else np.asarray(vp.rotation, dtype=float).tobytes())
            light = vp.light_source
            light_key = (None if light is None
                         else np.asarray(light, dtype=float).tobytes())
            vp_key = (vp.center, vp.height, vp.unit_height, rot_key,
                      vp.frame_center, vp.focal_distance, vp.exponential,
                      light_key)
        return (
            pts.shape, pts.tobytes(),
            None if frgbas is None else (frgbas.shape, frgbas.tobytes()),
            None if srgbas is None else (srgbas.shape, srgbas.tobytes()),
            None if prgbas is None else (prgbas.shape, prgbas.tobytes()),
            swk, float(a), float(rot),
            None if parent_offset is None
            else tuple(float(v) for v in parent_offset),
            w, h, vp_key,
            mob.__dict__.get('_grow_scale', 1.0),
            None if gp is None else tuple(float(v) for v in gp),
            mob.__dict__.get('_rotation_about_point') is not None,
            float(mob.__dict__.get('_baseline_dy', 0.0) or 0.0),
            float(mob.__dict__.get('_vulkan_progress', 1.0)),
            mob.__dict__.get('_vulkan_progress_upper'),
            mob.__dict__.get('_vulkan_progress_lower'),
            mob.__dict__.get('_vulkan_points_partial', False),
            color_key,
        )

    def _family_state(self, root, angle):
        """A signature of everything that can change a whole subtree's paint."""
        vp = get_viewport()
        if vp is None:
            vp_key = None
        else:
            light = vp.light_source
            vp_key = (
                vp.center, vp.height, vp.unit_height,
                None if vp.rotation is None
                else np.asarray(vp.rotation, dtype=float).tobytes(),
                vp.frame_center, vp.focal_distance, vp.exponential,
                None if light is None
                else np.asarray(light, dtype=float).tobytes(),
            )
        parts = []
        stack = [root]
        while stack:
            m = stack.pop()
            stack.extend(getattr(m, 'submobjects', ()) or ())
            pts = m.points
            frgbas = m.__dict__.get('fill_rgbas')
            srgbas = m.__dict__.get('stroke_rgbas')
            prgbas = m.__dict__.get('rgbas')
            sw = m.__dict__.get('stroke_width')
            if isinstance(sw, (int, float)):
                swk = float(sw)
            else:
                try:
                    swk = np.asarray(sw).tobytes()
                except Exception:
                    swk = repr(sw)
            gp = m.__dict__.get('_grow_point')
            la = m.__dict__.get('_letter_alphas')
            try:
                la_key = None if la is None else np.asarray(la).tobytes()
            except Exception:
                la_key = repr(la)
            try:
                black_fill = (frgbas is None or len(frgbas) == 0
                              or not np.any(frgbas[:, :3]))
            except Exception:
                black_fill = True
            color_key = (id(m.__dict__.get('color')) if black_fill else None)
            parts.append((
                id(m), pts.shape, pts.tobytes(),
                None if frgbas is None else (frgbas.shape, frgbas.tobytes()),
                None if srgbas is None else (srgbas.shape, srgbas.tobytes()),
                None if prgbas is None else (prgbas.shape, prgbas.tobytes()),
                swk, get_anim_opacity(m), get_anim_rotation(m),
                m.__dict__.get('_grow_scale', 1.0),
                None if gp is None else tuple(float(v) for v in gp),
                m.__dict__.get('_rotation_about_point') is not None,
                float(m.__dict__.get('_baseline_dy', 0.0) or 0.0),
                float(m.__dict__.get('_vulkan_progress', 1.0)),
                m.__dict__.get('_vulkan_progress_upper'),
                m.__dict__.get('_vulkan_progress_lower'),
                m.__dict__.get('_vulkan_points_partial', False),
                bool(getattr(m, '_is_text', False)),
                bool(m.__dict__.get('_transforming', False)),
                bool(m.__dict__.get('_write_active', False)),
                la_key,
                color_key,
            ))
        return (float(angle), vp_key, tuple(parts))

    @staticmethod
    def _root_has_updaters(mob):
        """True when any member of this root carries active updaters.

        ``_family_state`` walks and hashes every point/colour array in the
        subtree each frame so a static root can be replayed.  A root driven by
        updaters changes every frame, so that signature can never match; it was
        pure overhead (measured ~4 ms/frame of a 10-Text scene, where each Text
        carries a shift updater on itself).
        """
        stack = [mob]
        while stack:
            m = stack.pop()
            d = m.__dict__
            if d.get('updaters'):
                return True
            subs = d.get('submobjects')
            if subs:
                stack.extend(subs)
        return False

    def _paint_root_cached(self, cam, roots, idx, mob, angle, fixed_ids,
                           cam_images, skip_family, prefix_roots=None,
                           prefix_idx=None):
        """Paint one direct-mode root, replaying a static subtree's calls."""
        paint = self._root_paint(cam, roots, idx, mob, angle, fixed_ids,
                                 cam_images, skip_family,
                                 prefix_roots=prefix_roots,
                                 prefix_idx=prefix_idx)
        if self._root_has_updaters(mob):
            # Always repaint (never replay) an updater-driven root, marking the
            # paint unstable so its leaves also skip their per-leaf signatures.
            prev = getattr(self, '_paint_unstable', False)
            self._paint_unstable = True
            try:
                paint()
            finally:
                self._paint_unstable = prev
            return
        try:
            sig = self._family_state(mob, angle) + (id(self.dll),)
        except Exception:
            paint()
            return
        self._replay_or_record(mob, sig, '_rtm_root_cache', paint)

    def _replay_or_record(self, mob, sig, key, send):
        """Replay a cached send; record only once the state has gone stable.

        Animated content changes its signature on every frame, so recording
        then would be pure overhead.  The first unchanged frame after a change
        records; later frames replay.
        """
        last_key = key + '_last'
        if mob.__dict__.get(last_key) == sig:
            cached = mob.__dict__.get(key)
            if cached is not None and cached[0] == sig:
                for fn, args in cached[1]:
                    fn(*args)
                return True
            rec = _ReplayDLL(self.dll)
            prev_unstable = getattr(self, '_paint_unstable', False)
            self.dll = rec
            self._paint_unstable = True
            try:
                send()
            finally:
                self.dll = rec.real
                self._paint_unstable = prev_unstable
            try:
                mob.__dict__[key] = (sig, rec.calls)
            except Exception:
                pass
            return True
        try:
            mob.__dict__[last_key] = sig
        except Exception:
            pass
        prev = getattr(self, '_paint_unstable', False)
        self._paint_unstable = True
        try:
            send()
        finally:
            self._paint_unstable = prev
        return True

    def _cached_sender_leaf(self, mob, sig, send):
        """Replay a leaf sender's recorded native calls when nothing changed."""
        return self._replay_or_record(mob, sig, '_rtm_sender_cache', send)

    def _cached_vmobject_leaf(self, mob, a, w, h, rot, parent_offset,
                              is_text=False):
        """`_send_vmobject` with a replay cache for a static leaf."""
        if getattr(self, '_paint_unstable', False):
            self._send_vmobject(mob, a, w, h, parent_offset, rot,
                                is_text=is_text)
            return True
        sig = self._leaf_state(mob, a, w, h, rot, parent_offset) + (
            id(self.dll),)
        return self._replay_or_record(
            mob, sig, '_rtm_vm_cache',
            lambda: self._send_vmobject(mob, a, w, h, parent_offset, rot,
                                        is_text=is_text))

    @_memo_per_sync
    def _batch_line_ok(self, mob):
        """True when `_send_line_batch` reproduces `_send_line` exactly."""
        if type(mob) is not Line or mob.submobjects:
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        cap = getattr(mob, 'cap_style', None)
        cap_name = getattr(cap, 'name', '') if cap is not None else ''
        if not cap_name and isinstance(cap, int):
            cap_name = {1: 'ROUND', 3: 'SQUARE'}.get(cap, '')
        if not cap_name and cap is not None:
            cap_name = str(cap)
        if str(cap_name).upper() in ('ROUND', 'BUTT', 'SQUARE'):
            return False
        if len(mob.points) != 4:
            return False
        return self._path_is_a_straight_cubic(mob)

    def _send_line_batch(self, mobs):
        """Vectorised send for a run of plain, full-progress `Line`s."""
        w, h = self.win_w, self.win_h
        pts = np.stack([m.points for m in mobs])
        s = pts[:, 0, :]
        e = pts[:, -1, :]
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx1 = cx + s[:, 0] * scale
            sy1 = cy - s[:, 1] * scale
            sx2 = cx + e[:, 0] * scale
            sy2 = cy - e[:, 1] * scale
        else:
            vp = get_viewport()
            sx1, sy1 = vp.project_points(s[:, 0], s[:, 1], s[:, 2], w, h)
            sx2, sy2 = vp.project_points(e[:, 0], e[:, 1], e[:, 2], w, h)
        rgba = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                         for m in mobs])
        so = np.array([alpha_max(m.stroke_rgbas)
                       for m in mobs])
        px_scale = 0.01 * (h / self._unit_frame_height())
        px = np.array([get_stroke_w(m) * px_scale for m in mobs])
        alphas = np.array([get_anim_opacity(m) for m in mobs]) * so
        r = (rgba[:, 0] * 255).astype(np.int64)
        g = (rgba[:, 1] * 255).astype(np.int64)
        b = (rgba[:, 2] * 255).astype(np.int64)
        keep = ((np.abs(sx2 - sx1) >= 1e-6) | (np.abs(sy2 - sy1) >= 1e-6))
        keep &= (px > 0) & (alphas > 0)
        layer_cache = {}
        dll = self.dll
        for i in np.flatnonzero(keep):
            key = (round(float(px[i]), 9), round(float(alphas[i]), 9))
            layers = layer_cache.get(key)
            if layers is None:
                layers = tuple(self._stroke_layers(float(px[i]),
                                                   float(alphas[i])))
                layer_cache[key] = layers
            x1, y1 = float(sx1[i]), float(sy1[i])
            x2, y2 = float(sx2[i]), float(sy2[i])
            ri, gi, bi = int(r[i]), int(g[i]), int(b[i])
            for _w, _a in layers:
                dll.AddLine(x1, y1, x2, y2, _w, ri, gi, bi, _a)

    @_memo_per_sync
    def _batch_circle_ok(self, mob):
        """True when `_send_circle_batch` reproduces `_send_circle` exactly."""
        if type(mob) is not Circle or mob.submobjects:
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if d.get('_rtm_anim_rotation', 0.0) != 0.0:
            return False
        if d.get('_rtm_anim_opacity', 1.0) <= 0.0:
            return False
        flat = self.__dict__.get('_batch_flat_2d')
        if flat is None:
            vp = get_viewport()
            flat = vp is None or vp.rotation is None
            self.__dict__['_batch_flat_2d'] = flat
        if not flat:
            return False
        frgbas = d.get('fill_rgbas')
        try:
            nf = 0 if frgbas is None else len(frgbas)
            if nf == 0:
                fill_opacity = 0.0
            elif nf == 1:
                row = frgbas[0]
                try:
                    fill_opacity = float(row[3])
                except (IndexError, TypeError):
                    fill_opacity = 1.0
            else:
                fill_opacity = float(np.asarray(frgbas)[:, 3].max())
        except Exception:
            return False
        srgbas = d.get('stroke_rgbas')
        try:
            if srgbas is None:
                stroke_opacity = alpha_max(mob.stroke_rgbas)
            else:
                ns = len(srgbas)
                if ns == 0:
                    stroke_opacity = 0.0
                elif ns == 1:
                    row = srgbas[0]
                    try:
                        stroke_opacity = float(row[3])
                    except (IndexError, TypeError):
                        stroke_opacity = 1.0
                else:
                    stroke_opacity = float(np.asarray(srgbas)[:, 3].max())
        except Exception:
            stroke_opacity = 0.0
        if fill_opacity <= 0.001 and (stroke_opacity <= 0.0
                                      or _stroke_w_fast(mob) <= 0.0):
            return False
        if fill_opacity > 0.001 and nf > 1:
            return False
        # Roundness is validated for the whole run in one vectorised pass;
        # doing it per circle was the dominant cost on moving scenes.
        return len(mob.points) == 32

    def _circle_run_from(self, roots, idx, last_owner, skip_ids, auto_ids,
                         cam_images, fixed_ids):
        """Collect a consecutive run of batch-eligible plain Circles.

        A dense 2D Circle scene has hundreds of identical leaves; validating
        them one by one through the memoised predicate costs ~0.8 ms/frame.
        This tighter run-level validation keeps the exact same conditions as
        `_batch_circle_ok` but avoids the per-leaf wrapper/cache bookkeeping.
        Returns ``(run, next_index)`` or ``None``.
        """
        first = roots[idx]
        if (type(first) is not Circle or first.submobjects
                or idx in cam_images or id(first) in fixed_ids):
            return None
        run = [first]
        nroots = len(roots)
        j = idx + 1
        while j < nroots:
            cand = roots[j]
            if (type(cand) is not Circle or cand.submobjects
                    or (skip_ids and id(cand) in skip_ids)
                    or id(cand) in auto_ids
                    or last_owner.get(id(cand), j) != j
                    or j in cam_images or id(cand) in fixed_ids):
                break
            run.append(cand)
            j += 1
        if len(run) < 4:
            return None
        flat = self.__dict__.get('_batch_flat_2d')
        if flat is None:
            vp = get_viewport()
            flat = vp is None or vp.rotation is None
            self.__dict__['_batch_flat_2d'] = flat
        if not flat:
            return None
        for mob in run:
            d = mob.__dict__
            if ('_transforming' in d or '_rotation_about_point' in d
                    or '_vulkan_progress_upper' in d):
                return None
            if float(d.get('_vulkan_progress', 1.0)) < 1.0:
                return None
            if (d.get('_grow_scale', 1.0) != 1.0
                    or d.get('_grow_point') is not None):
                return None
            if d.get('_rtm_anim_rotation', 0.0) != 0.0:
                return None
            if d.get('_rtm_anim_opacity', 1.0) <= 0.0:
                return None
            frgbas = d.get('fill_rgbas')
            try:
                nf = 0 if frgbas is None else len(frgbas)
                if nf == 0:
                    fill_opacity = 0.0
                elif nf == 1:
                    row = frgbas[0]
                    try:
                        fill_opacity = float(row[3])
                    except (IndexError, TypeError):
                        fill_opacity = 1.0
                else:
                    fill_opacity = float(np.asarray(frgbas)[:, 3].max())
            except Exception:
                return None
            srgbas = d.get('stroke_rgbas')
            try:
                if srgbas is None:
                    stroke_opacity = alpha_max(mob.stroke_rgbas)
                else:
                    ns = len(srgbas)
                    if ns == 0:
                        stroke_opacity = 0.0
                    elif ns == 1:
                        row = srgbas[0]
                        try:
                            stroke_opacity = float(row[3])
                        except (IndexError, TypeError):
                            stroke_opacity = 1.0
                    else:
                        stroke_opacity = float(np.asarray(srgbas)[:, 3].max())
            except Exception:
                stroke_opacity = 0.0
            if fill_opacity <= 0.001 and (
                    stroke_opacity <= 0.0 or _stroke_w_fast(mob) <= 0.0):
                return None
            if fill_opacity > 0.001 and nf > 1:
                return None
            if len(mob.points) != 32:
                return None
        return run, j

    def _send_circle_batch(self, mobs):
        """Vectorised send for a run of stroke-only, full-progress Circles."""
        from real_time_manim.render.shapes.primitives import _unit_circle

        w, h = self.win_w, self.win_h
        pts_all = np.stack([m.points for m in mobs])
        pts_all = np.ascontiguousarray(pts_all, dtype=np.float64)
        n = len(mobs)
        classify = getattr(self, "_classify_circles", None)
        if classify is not None:
            # One native call for the whole run: closed / equal-radius /
            # control-points-on-the-circle, plus the centres.  Same arithmetic
            # as the numpy block below (2-3 ms per 800-circle frame saved).
            valid_u8 = np.empty(n, dtype=np.uint8)
            cx = np.empty(n, dtype=np.float64)
            cy = np.empty(n, dtype=np.float64)
            rr = np.empty(n, dtype=np.float64)
            ptr = ctypes.POINTER(ctypes.c_double)
            classify(pts_all.ctypes.data_as(ptr), n, pts_all.shape[1],
                     valid_u8.ctypes.data_as(ctypes.POINTER(ctypes.c_ubyte)),
                     cx.ctypes.data_as(ptr), cy.ctypes.data_as(ptr),
                     rr.ctypes.data_as(ptr))
            valid = valid_u8.astype(bool)
            centres = np.stack([cx, cy], axis=1)
        else:
            anchors = pts_all[:, 0::4, :]
            first = pts_all[:, 0, :]
            last = pts_all[:, -1, :]
            closed = ((np.abs(first[:, 0] - last[:, 0]) < 1e-3)
                      & (np.abs(first[:, 1] - last[:, 1]) < 1e-3))
            lo = anchors.min(axis=1)
            hi = anchors.max(axis=1)
            centres = (lo + hi) / 2.0
            d = np.linalg.norm(anchors[:, :, :2] - centres[:, None, :2], axis=2)
            rmin = d.min(axis=1)
            rmax = d.max(axis=1)
            valid = closed & (rmin > 0.0) & (rmax <= rmin * 1.001)
            cubics = pts_all.reshape(len(mobs), -1, 4, 3)[:, :, :, :2]
            t = np.array([0.25, 0.5, 0.75])[:, None]
            u = 1.0 - t
            b = (u ** 3 * cubics[:, :, 0][:, :, None, :]
                 + 3.0 * u ** 2 * t * cubics[:, :, 1][:, :, None, :]
                 + 3.0 * u * t ** 2 * cubics[:, :, 2][:, :, None, :]
                 + t ** 3 * cubics[:, :, 3][:, :, None, :])
            dist = np.linalg.norm(b - centres[:, None, None, :2], axis=3)
            valid &= np.all(
                np.abs(dist - rmin[:, None, None]) <= rmin[:, None, None] * 0.01,
                axis=(1, 2))
        for i in np.flatnonzero(~valid):
            self._send_vmobject(mobs[int(i)], 1.0, w, h, None, 0.0)
        if not np.any(valid):
            return
        if not np.all(valid):
            keep = np.flatnonzero(valid)
            mobs = [mobs[int(i)] for i in keep]
            pts_all = pts_all[keep]
            centres = centres[keep]
        n = len(mobs)
        radii = np.linalg.norm(pts_all[:, 0, :2] - centres[:, :2], axis=1)
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx = cx + centres[:, 0] * scale
            sy = cy - centres[:, 1] * scale
        else:
            vp = get_viewport()
            sx, sy = vp.project_points(centres[:, 0], centres[:, 1],
                                       centres[:, 2], w, h)
        scale_y = h / self._visible_frame_height()
        sr = radii * scale_y
        px_scale = 0.01 * (h / self._unit_frame_height())
        px = np.array([_stroke_w_fast(m) * px_scale for m in mobs])
        srgbas = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                           for m in mobs])
        so = np.array([alpha_max(m.stroke_rgbas)
                       for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs])
        alphas = anim * so
        r = (srgbas[:, 0] * 255).astype(np.int64)
        g = (srgbas[:, 1] * 255).astype(np.int64)
        b = (srgbas[:, 2] * 255).astype(np.int64)
        fill_rgb = np.array([_fill_rgb_i(m) for m in mobs], dtype=np.int64)
        fo = np.array([alpha_max(m.fill_rgbas)
                       if len(m.fill_rgbas) else 0.0 for m in mobs])
        run = getattr(self, "_add_circle_run", None)
        if run is not None:
            # One native call for the whole run: the fill discs, the ring
            # vertices and the stroke-layer split (draw_state.c:AddCircleRun).
            # The Python loop below stays as the fallback for a library
            # without that entry.
            _dptr = ctypes.POINTER(ctypes.c_double)
            _iptr = ctypes.POINTER(ctypes.c_int)
            _asf = np.ascontiguousarray
            _stroke = np.empty((n, 3), dtype=np.int32)
            _stroke[:, 0] = r
            _stroke[:, 1] = g
            _stroke[:, 2] = b
            run(n,
                _asf(sx, dtype=np.float64).ctypes.data_as(_dptr),
                _asf(sy, dtype=np.float64).ctypes.data_as(_dptr),
                _asf(sr, dtype=np.float64).ctypes.data_as(_dptr),
                _asf(px, dtype=np.float64).ctypes.data_as(_dptr),
                _asf(_stroke, dtype=np.int32).ctypes.data_as(_iptr),
                _asf(alphas, dtype=np.float64).ctypes.data_as(_dptr),
                _asf(fill_rgb, dtype=np.int32).ctypes.data_as(_iptr),
                _asf(anim * fo, dtype=np.float64).ctypes.data_as(_dptr))
            return
        dll = self.dll
        from real_time_manim.render.shapes.primitives import curve_segments
        batch_circles = getattr(self, "_add_circles", None)
        if batch_circles is not None:
            # One crossing for the whole run instead of 800 (draw_state.c
            # AddCircles pushes the same CMD_CIRCLE entries in order).
            _xy = np.empty((n, 2), dtype=np.float32)
            _xy[:, 0] = sx
            _xy[:, 1] = sy
            _rad = np.ascontiguousarray(sr, dtype=np.float32)
            _rgbs = np.ascontiguousarray(fill_rgb, dtype=np.int32)
            _fa = np.ascontiguousarray(anim * fo, dtype=np.float32)
            batch_circles(n, _xy.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                          _rad.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                          _rgbs.ctypes.data_as(ctypes.POINTER(ctypes.c_int)),
                          _fa.ctypes.data_as(ctypes.POINTER(ctypes.c_float)))
        else:
            for i in range(n):
                fr, fg, fb = int(fill_rgb[i, 0]), int(fill_rgb[i, 1]), int(fill_rgb[i, 2])
                dll.AddCircle(float(sx[i]), float(sy[i]), float(sr[i]),
                              fr, fg, fb, 0, 0, 0, 0.0, 1.0,
                              float(anim[i] * fo[i]))
        # Group outlines by segment count so each group needs one numpy pass
        # and one ctypes copy; the per-circle call only gets a pointer offset.
        # `curve_segments` is inlined for the whole run: it is sqrt+ceil per
        # circle and almost every circle lands on the same count (48 below
        # 135 px), so the dict ends up with one entry anyway.
        _big = sr > 135.0
        segs_all = np.full(n, 48, dtype=np.int64)
        if _big.any():
            segs_all[_big] = np.ceil(
                48.0 * np.sqrt(sr[_big] / 135.0)).astype(np.int64)
        np.clip(segs_all, 3, 2048, out=segs_all)
        groups = {}
        for i in range(n):
            groups.setdefault(int(segs_all[i]), []).append(i)
        ptr_type = ctypes.POINTER(ctypes.c_float)
        layer_cache = {}
        for segs, idxs in groups.items():
            c, s = _unit_circle(segs)
            idxs_arr = np.asarray(idxs, dtype=np.intp)
            xy = np.empty((len(idxs), segs + 1, 2), dtype=np.float32)
            xy[:, :, 0] = sx[idxs_arr, None] + c[None, :] * sr[idxs_arr, None]
            xy[:, :, 1] = sy[idxs_arr, None] - s[None, :] * sr[idxs_arr, None]
            flat = np.ascontiguousarray(xy.reshape(-1))
            coords = (ctypes.c_float * flat.size).from_buffer_copy(flat)
            stride = (segs + 1) * 2 * 4
            # One native call for the whole group when the DLL has the batched
            # entry: same AddLineStripImpl per layer entry, minus 800 ctypes
            # crossings (~4 ms on an 800-circle frame).
            batch = getattr(self, "_add_line_strips", None)
            if batch is not None:
                strip_idx = []
                widths = []
                layer_alphas = []
                rgbs = []
                for k, i in enumerate(idxs):
                    key = (round(float(px[i]), 9), round(float(alphas[i]), 9))
                    layers = layer_cache.get(key)
                    if layers is None:
                        layers = tuple(self._stroke_layers(float(px[i]),
                                                           float(alphas[i])))
                        layer_cache[key] = layers
                    ri, gi, bi = int(r[i]), int(g[i]), int(b[i])
                    for _w, _al in layers:
                        strip_idx.append(k)
                        widths.append(int(_w))
                        layer_alphas.append(float(_al))
                        rgbs.extend((ri, gi, bi))
                if strip_idx:
                    batch(
                        len(strip_idx), coords, segs + 1,
                        np.asarray(strip_idx, dtype=np.int32).ctypes.data_as(
                            ctypes.POINTER(ctypes.c_int)),
                        np.asarray(widths, dtype=np.int32).ctypes.data_as(
                            ctypes.POINTER(ctypes.c_int)),
                        np.asarray(rgbs, dtype=np.int32).ctypes.data_as(
                            ctypes.POINTER(ctypes.c_int)),
                        np.asarray(layer_alphas, dtype=np.float32).ctypes.data_as(
                            ctypes.POINTER(ctypes.c_float)))
                continue
            for k, i in enumerate(idxs):
                base = ctypes.cast(ctypes.byref(coords, k * stride), ptr_type)
                key = (round(float(px[i]), 9), round(float(alphas[i]), 9))
                layers = layer_cache.get(key)
                if layers is None:
                    layers = tuple(self._stroke_layers(float(px[i]),
                                                       float(alphas[i])))
                    layer_cache[key] = layers
                for _w, _al in layers:
                    dll.AddLineStrip(base, None, segs + 1, _w,
                                     int(r[i]), int(g[i]), int(b[i]), _al)

    @_memo_per_sync
    def _batch_quad_ok(self, mob):
        """True when `_send_quad_batch` reproduces `_send_vmobject` exactly."""
        if mob.submobjects or not isinstance(mob, VMobject):
            return False
        if isinstance(mob, (Circle, Line, Square, Rectangle, Ellipse, Dot,
                            Arc, Polygon, Polygram, Arrow, DashedLine, Point,
                            MathTexPart)):
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d or '_write_active' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        if getattr(mob, 'shade_in_3d', False):
            return False
        if getattr(mob, 'background_stroke_width', 0):
            return False
        pts = mob.points
        if len(pts) != 16:
            return False
        if not (abs(pts[0][0] - pts[-1][0]) < 1e-6
                and abs(pts[0][1] - pts[-1][1]) < 1e-6):
            return False
        frgbas = d.get('fill_rgbas')
        srgbas = d.get('stroke_rgbas')
        if frgbas is None or len(frgbas) != 1:
            return False
        if srgbas is None or len(srgbas) != 1:
            return False
        fa_max = alpha_max(frgbas)
        sw_manim = get_stroke_w(mob)
        if fa_max > 0.001 and not np.any(np.asarray(frgbas[0][:3], dtype=float)):
            return False
        if sw_manim > 0.0 and not np.any(np.asarray(srgbas[0][:3],
                                                    dtype=float)):
            return False
        return self._edges_are_straight(pts)

    def _run_state(self, mobs, a=1.0):
        """Cheap signature of a whole homogeneous run (for batch replay)."""
        pts = np.stack([m.points for m in mobs])
        fr = np.stack([np.asarray(m.fill_rgbas[0], dtype=float)
                       for m in mobs])
        sr = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                       for m in mobs])
        sw = np.array([get_stroke_w(m) for m in mobs], dtype=float)
        anim = np.array([get_anim_opacity(m) for m in mobs],
                        dtype=float) * a
        vp = get_viewport()
        if vp is None:
            vp_key = None
        else:
            vp_key = (
                vp.center, vp.height, vp.unit_height,
                None if vp.rotation is None
                else np.asarray(vp.rotation, dtype=float).tobytes(),
                vp.frame_center, vp.focal_distance, vp.exponential,
            )
        return (pts.shape, pts.tobytes(), fr.tobytes(), sr.tobytes(),
                sw.tobytes(), anim.tobytes(), vp_key)

    def _send_quad_batch(self, mobs, a=1.0):
        """Vectorised fill+stroke send for a run of closed flat quads."""
        try:
            sig = self._run_state(mobs, a)
        except Exception:
            sig = None
        if sig is None:
            return self._send_quad_batch_uncached(mobs, a)
        return self._replay_or_record(
            mobs[0], sig, '_rtm_quad_run',
            lambda: self._send_quad_batch_uncached(mobs, a))

    def _send_quad_batch_uncached(self, mobs, a=1.0):
        w, h = self.win_w, self.win_h
        n = len(mobs)
        pts_all = np.stack([m.points for m in mobs])
        flat3 = pts_all.reshape(-1, 3)
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx = cx + flat3[:, 0] * scale
            sy = cy - flat3[:, 1] * scale
        else:
            vp = get_viewport()
            sx, sy = vp.project_points(flat3[:, 0], flat3[:, 1], flat3[:, 2],
                                       w, h)
        flat = np.zeros((len(flat3), 3), dtype=np.float32)
        flat[:, 0] = sx
        flat[:, 1] = sy
        flat = flat.reshape(n, 16, 3)
        # stroke walks the cubic end anchors (p3 of each cubic) after p0.
        stroke_idx = np.array([0, 3, 7, 11, 15], dtype=np.intp)
        stroke_xy = flat[:, stroke_idx, :2]
        frgbas = np.stack([np.asarray(m.fill_rgbas[0], dtype=float)
                           for m in mobs])
        srgbas = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                           for m in mobs])
        so = np.array([alpha_max(m.stroke_rgbas)
                       for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        fa = frgbas[:, 3]
        fri = np.round(frgbas[:, 0] * 255).astype(np.int64)
        fgi = np.round(frgbas[:, 1] * 255).astype(np.int64)
        fbi = np.round(frgbas[:, 2] * 255).astype(np.int64)
        sri = np.round(srgbas[:, 0] * 255).astype(np.int64)
        sgi = np.round(srgbas[:, 1] * 255).astype(np.int64)
        sbi = np.round(srgbas[:, 2] * 255).astype(np.int64)
        px = np.array([self._stroke_width(m) for m in mobs])
        stroke_w = np.where(px > 0, np.maximum(1.0, px), 0.0)
        fill_alpha = np.minimum(1.0, fa)
        vis_fill = np.minimum(1.0, fa * anim)
        show_fill = vis_fill > 0.01
        alphas = np.minimum(1.0, so * anim)
        do_stroke = (alphas > 0.01) & (px > 0)
        coords_fill = (ctypes.c_float * flat.size).from_buffer_copy(
            np.ascontiguousarray(flat.reshape(-1)))
        coords_stroke = (ctypes.c_float * stroke_xy.size).from_buffer_copy(
            np.ascontiguousarray(stroke_xy.reshape(-1)))
        alph = np.repeat(alphas.astype(np.float32)[:, None], 5, axis=1)
        alphas_ct = (ctypes.c_float * alph.size).from_buffer_copy(
            np.ascontiguousarray(alph.reshape(-1)))
        ptr_t = ctypes.POINTER(ctypes.c_float)
        dll = self.dll
        stride_f = 16 * 3 * 4
        stride_s = 5 * 2 * 4
        stride_a = 5 * 4
        for i in range(n):
            fp = ctypes.cast(ctypes.byref(coords_fill, i * stride_f), ptr_t)
            dll.AddBezierPath(
                fp, 16,
                int(sri[i]), int(sgi[i]), int(sbi[i]), float(stroke_w[i]),
                int(fri[i]), int(fgi[i]), int(fbi[i]), float(fill_alpha[i]),
                1.0, 0, 1 if show_fill[i] else 0, float(anim[i]),
                int(fri[i]), int(fgi[i]), int(fbi[i]),
                0.0, 0.0, 0.0, 0.0)
            if do_stroke[i]:
                sp = ctypes.cast(ctypes.byref(coords_stroke, i * stride_s),
                                 ptr_t)
                ap = ctypes.cast(ctypes.byref(alphas_ct, i * stride_a), ptr_t)
                add_line_strip(dll, sp, ap, 5, float(px[i]),
                               sri[i], sgi[i], sbi[i], 1.0)
        # The replay cache stores the cast pointers above; keep their backing
        # arrays alive as long as that cache lives.
        try:
            mobs[0].__dict__['_rtm_quad_buffers'] = (
                coords_fill, coords_stroke, alphas_ct)
        except Exception:
            pass

    @_memo_per_sync
    def _batch_face_ok(self, mob):
        """True when the face run reproduces `_send_vmobject` exactly.

        A ``Surface`` is thousands of 16-point cells, and each used to pay the
        generic sender's compatibility ``getattr``s, its own numpy projection,
        the stroke walk and the mitre repair for geometry that is a straight
        four-corner quad with one fill row and one stroke row.  The run sender
        replays exactly the ``AddBezierPath`` + ``AddLineStrip`` pair the
        generic path emits, so this predicate only has to prove that every
        branch of that path (flat/gradient fill, progress cut, silhouette,
        write stroke, background stroke, grow/baseline transforms) is the one
        the run reproduces.  Anything else declines and takes the old path.
        """
        d = mob.__dict__
        # Cheap structural discriminator first: a shaded 16-point cell is the
        # only shape this sender speaks.
        if not d.get('shade_in_3d', False):
            return False
        pts = d.get('points')
        if not isinstance(pts, np.ndarray) or pts.shape != (16, 3):
            return False
        if d.get('submobjects'):
            return False
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d or '_write_active' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if float(d.get('_baseline_dy', 0.0) or 0.0) != 0.0:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if d.get('background_image') is not None:
            return False
        if d.get('background_stroke_width', 0):
            return False
        frgbas = d.get('fill_rgbas')
        srgbas = d.get('stroke_rgbas')
        if frgbas is None or len(frgbas) != 1:
            return False
        if srgbas is None or len(srgbas) != 1:
            return False
        if not isinstance(d.get('stroke_width'), (int, float)):
            return False
        # A zero stroke colour makes the generic path fall back to the lit fill
        # colour; the run sender always uses the stroke rgba.
        s0 = srgbas[0]
        if not (s0[0] or s0[1] or s0[2]):
            return False
        if not isinstance(mob, VMobject):
            return False
        if isinstance(mob, (Circle, Line, Square, Rectangle, Ellipse, Dot,
                            Arc, Polygon, Polygram, Arrow, DashedLine, Point,
                            MathTexPart)):
            return False
        # The fill branch below is the `shaded_fill_gradient` one; without a 3D
        # viewport and its light the generic path paints a flat colour instead.
        vp = get_viewport()
        if (vp is None or vp.rotation is None or vp.light_source is None
                or not hasattr(vp, 'project_points')):
            return False
        # A derived fixed-orientation viewport belongs to a different send.
        if getattr(vp, 'active_func', None) is not None:
            return False
        table = getattr(vp, 'fixed_orientation', None)
        if table and id(mob) in table:
            return False
        # The fill is the same AddBezierPath either way, and the stroke walk's
        # flatness test is done in screen space at flush time (`_prepare_face_run`),
        # so a control point that drifts off its chord in world units is not a
        # reason to decline here.
        return True

    def _face_depth_key_map(self, subs, viewport):
        """Vectorised `depth_key` for a container of shaded 16-point cells.

        Returns ``{id(mob): key}`` or None when the children are not the shape
        `depth_key`'s leaf branch handles, so the scalar path stays the
        fallback.  The bbox centre is `path_extent`'s anchor slice
        (``points[0::4]`` plus ``points[3::4]``) and the projection is the very
        same left-to-right dot, so the keys are bit-identical.
        """
        rot = getattr(viewport, 'rotation', None)
        if rot is None:
            return None
        # Cheap shape pass first: a Text root under a 3D camera has thousands
        # of glyph children, and stacking them only to reject the container is
        # pure cost.
        for s in subs:
            d = s.__dict__
            if not d.get('shade_in_3d', False):
                return None
            pts = d.get('points')
            if not isinstance(pts, np.ndarray) or pts.shape != (16, 3):
                return None
            group = d.get('z_index_group')
            if group is not None and group is not s:
                return None
            if d.get('n_points_per_cubic_curve', 4) != 4:
                # `path_extent` slices `points[0::k]` / `points[k-1::k]`.
                return None
        try:
            pts = np.stack([s.__dict__['points'] for s in subs])
        except Exception:
            return None
        anchors = pts[:, (0, 4, 8, 12, 3, 7, 11, 15), :]
        lo = anchors.min(axis=1)
        hi = anchors.max(axis=1)
        centre = (lo + hi) / 2.0
        r = np.asarray(rot, dtype=float)
        keys = (r[2, 0] * centre[:, 0] + r[2, 1] * centre[:, 1]
                + r[2, 2] * centre[:, 2])
        return {id(s): float(k) for s, k in zip(subs, keys)}

    def _face_run_append(self, mob, a):
        """Park one face for the next `_face_run_flush` (paint order kept)."""
        run = self.__dict__.get('_face_run')
        if run is None:
            run = self._face_run = []
        depth = float(self.__dict__.get('_paint_depth_value', 0.5))
        run.append((mob, float(a), depth))

    def _face_run_drop(self):
        """Throw away a run left over by an aborted sync."""
        self.__dict__.pop('_face_run', None)

    def _face_run_flush(self):
        """Emit the pending face run in one native call, or per face.

        Flushed before any other paint (and at the end of a sync) so the
        command list keeps the exact order the per-face senders produced --
        which is also what keeps the native bezier/strip caps selecting the
        same shapes as before.
        """
        run = self.__dict__.pop('_face_run', None)
        if not run:
            return
        add = getattr(self, '_add_face_run', None)
        if add is None or self.dll is not getattr(self, '_native_dll', None):
            # Older library (or a recorder/replay DLL): keep the old calls.
            self._send_face_run_fallback(run)
            return
        try:
            payload = self._prepare_face_run(run)
        except Exception:
            payload = None
        if payload is None:
            self._send_face_run_fallback(run)
            return
        args, keep = payload
        add(*args)
        # `keep` holds the packed arrays alive across the crossing; the native
        # calls copy everything out, so it can go as soon as this returns.
        del keep

    def _send_face_run_fallback(self, run):
        """One face at a time, keeping each unit's published paint depth.

        The run units carried their depth for `AddFaceRun`, but the per-face
        sender reads the native `g_paint_z` that the queue would have set --
        so publish it here before each face (a mesh behind the Surface would
        otherwise be depth-tested against the previous frame's last unit).
        """
        setter = getattr(self.dll, "SetPaintDepth", None)
        for mob, a, depth in run:
            if setter is not None:
                setter.argtypes = [ctypes.c_float]
                setter.restype = None
                setter(float(depth))
            self._send_vmobject(mob, a, self.win_w, self.win_h, None, 0.0)

    def _face_stroke_walk(self, row, half_w):
        """The `_send_vmobject` stroke walk for one 16-point face.

        Every cubic is sampled with its own length-aware count (a flat edge is
        its two endpoints), consecutive duplicates below 1e-3 collapse, and
        the mitre-room repair runs on the finished contour.  None means the
        walk split the contour (the batched sender cannot express that).
        """
        from real_time_manim.render.text.vmobject import (
            _cubic_stroke_samples, _mitre_room_filter)
        run_pts = []
        prev = None
        for si in range(4):
            idx = si * 4
            p0x, p0y = row[idx, 0], row[idx, 1]
            p1x, p1y = row[idx + 1, 0], row[idx + 1, 1]
            p2x, p2y = row[idx + 2, 0], row[idx + 2, 1]
            p3x, p3y = row[idx + 3, 0], row[idx + 3, 1]
            if (prev is not None
                    and (p0x - prev[0]) ** 2 + (p0y - prev[1]) ** 2 > 40.0):
                return None                          # a split contour
            seg_samples = _cubic_stroke_samples(
                p0x, p0y, p1x, p1y, p2x, p2y, p3x, p3y)
            for s in range(seg_samples + 1):
                t = s / seg_samples
                u = 1.0 - t
                bx = (u * u * u * p0x + 3 * u * u * t * p1x
                      + 3 * u * t * t * p2x + t * t * t * p3x)
                by = (u * u * u * p0y + 3 * u * u * t * p1y
                      + 3 * u * t * t * p2y + t * t * t * p3y)
                if (run_pts and abs(bx - run_pts[-1][0]) < 1e-3
                        and abs(by - run_pts[-1][1]) < 1e-3):
                    continue
                run_pts.append((bx, by))
            prev = (p3x, p3y)
        return _mitre_room_filter(run_pts, half_w)

    def _prepare_face_run(self, run):
        """Pack one batch of quad faces; None means "send them one by one".

        Mirrors `_send_vmobject`'s gradient branch for this exact shape: one
        numpy projection of every control point, one vectorised shading pass,
        then the per-face stroke walk and mitre repair (which is what the
        scalar code did, so a merged run still lays down the same polylines).
        """
        from real_time_manim.render.shapes.stroke import StrokeMixin
        w, h = self.win_w, self.win_h
        vp = get_viewport()
        n = len(run)
        mobs = [entry[0] for entry in run]
        anim = np.array([entry[1] for entry in run], dtype=np.float64)
        depths = np.array([entry[2] for entry in run], dtype=np.float32)
        pts = np.stack([m.__dict__['points'] for m in mobs])
        if pts.dtype != np.float64:
            pts = pts.astype(np.float64)

        flat = pts.reshape(-1, 3)
        sx, sy = vp.project_points(flat[:, 0], flat[:, 1], flat[:, 2], w, h)
        paths = np.empty((n, 16, 3), dtype=np.float32)
        paths[:, :, 0] = sx.reshape(n, 16)
        paths[:, :, 1] = sy.reshape(n, 16)
        paths[:, :, 2] = 0.0

        frgbas = np.stack([np.asarray(m.__dict__['fill_rgbas'], dtype=float)
                           for m in mobs])
        srgbas = np.stack([np.asarray(m.__dict__['stroke_rgbas'], dtype=float)
                           for m in mobs])
        first, last = shade_face_corners(pts, frgbas, vp.light_source)
        fill_rgb = (np.clip(first, 0.0, 1.0) * 255.0).astype(np.int32)
        fill_rgb2 = (np.clip(last, 0.0, 1.0) * 255.0).astype(np.int32)

        # The gradient axis is `manim_to_screen(points[0])` .. `(points[end])`
        # in the scalar path; the vectorised projector does the same arithmetic
        # in one pass (a per-face scalar loop cost ~26 ms on 9,800 cells).
        p0 = pts[:, 0, :]
        pe = pts[:, ((pts.shape[1] - 1) // 6) * 3, :]
        gx1, gy1 = vp.project_points(p0[:, 0], p0[:, 1], p0[:, 2], w, h)
        gx2, gy2 = vp.project_points(pe[:, 0], pe[:, 1], pe[:, 2], w, h)
        grad = np.empty((n, 4), dtype=np.float32)
        grad[:, 0] = gx1
        grad[:, 1] = gy1
        grad[:, 2] = gx2
        grad[:, 3] = gy2

        fa = frgbas[:, 0, 3]
        fill_alpha = np.minimum(1.0, fa)
        vis_fill = np.minimum(1.0, fa * anim)
        show_fill = np.ascontiguousarray((vis_fill > 0.01).astype(np.uint8))

        so = srgbas[:, 0, 3]
        stroke_alpha = np.minimum(1.0, so)
        vis_stroke = np.minimum(1.0, so * anim)
        px = (np.asarray([m.__dict__['stroke_width'] for m in mobs],
                         dtype=np.float64) * 0.01
              * (h / StrokeMixin._unit_frame_height()))
        has_stroke = (vis_stroke > 0.01) & (px > 0.0)
        # The `shade_in_3d` branch of `_send_vmobject`: the outline is a
        # sub-pixel band, so the integer native width drops to 0 and the
        # remaining fraction rides the per-vertex alpha.
        stroke_w = np.zeros(n)
        stroke_width_alpha = np.ones(n)
        pos = px > 0.0
        if pos.any():
            stroke_w[pos] = np.maximum(
                0.0, np.ceil(px[pos] - 1e-6) - 1.0)
            stroke_width_alpha[pos] = np.minimum(
                1.0, px[pos] / (stroke_w[pos] + 1.0))
        vertex_alpha = np.minimum(1.0, stroke_alpha * anim * stroke_width_alpha)
        stroke_rgb = np.rint(srgbas[:, 0, :3] * 255.0).astype(np.int32)
        stroke_width = np.floor(stroke_w).astype(np.int32)

        # One stroke polyline per face, exactly the cubic walk of
        # `_send_vmobject`.  The overwhelming majority of cells are flat on
        # screen (every cubic within 0.5 px of its chord), so their run is just
        # the five cubic anchors; only the curved/ambiguous ones take the
        # scalar sampling walk.  Both go through the same mitre-room repair --
        # vectorised first for the anchor runs, and the scalar filter for the
        # few corners that sit within the 1e-6 band around its cut-offs.
        from real_time_manim.render.text.vmobject import STROKE_STRAIGHT_PX
        p = paths.astype(np.float64)
        anchors = p[:, (0, 3, 7, 11, 15), :2]
        segs = p.reshape(n, 4, 4, 3)[:, :, :, :2]
        a0, a1 = segs[:, :, 0], segs[:, :, 1]
        a2, a3 = segs[:, :, 2], segs[:, :, 3]
        dx = a3[:, :, 0] - a0[:, :, 0]
        dy = a3[:, :, 1] - a0[:, :, 1]
        chord = np.linalg.norm(a3 - a0, axis=2)
        safe = np.maximum(chord, 1e-9)
        off1 = np.abs(dx * (a0[:, :, 1] - a1[:, :, 1])
                      - (a0[:, :, 0] - a1[:, :, 0]) * dy) / safe
        off2 = np.abs(dx * (a0[:, :, 1] - a2[:, :, 1])
                      - (a0[:, :, 0] - a2[:, :, 0]) * dy) / safe
        zero = chord <= 1e-9
        if np.any(zero):
            off1 = np.where(zero, np.hypot(a1[:, :, 0] - a0[:, :, 0],
                                          a1[:, :, 1] - a0[:, :, 1]), off1)
            off2 = np.where(zero, np.hypot(a2[:, :, 0] - a0[:, :, 0],
                                          a2[:, :, 1] - a0[:, :, 1]), off2)
        flat_metric = np.maximum(off1, off2)
        # Pure distance test, same cutoff as the scalar walk; keep a narrow
        # band around it on the exact scalar path so rounding cannot pick a
        # different sample count.
        curved = np.any(flat_metric > STROKE_STRAIGHT_PX + 1e-6, axis=1)
        ambiguous = np.any((flat_metric > STROKE_STRAIGHT_PX - 1e-6)
                           & (flat_metric < STROKE_STRAIGHT_PX + 1e-6), axis=1)
        dups = np.any((np.abs(np.diff(anchors, axis=1)) < 1e-3).all(axis=2),
                      axis=1)
        closed = ((np.abs(anchors[:, 0, 0] - anchors[:, 4, 0]) < 1e-3)
                  & (np.abs(anchors[:, 0, 1] - anchors[:, 4, 1]) < 1e-3))
        gap = np.any(((a0[:, 1:] - a3[:, :-1]) ** 2).sum(axis=2) > 39.0,
                     axis=1)
        simple = ~(curved | ambiguous | dups | ~closed | gap)
        simple_idx = np.flatnonzero(simple)

        runs_other = {}
        if simple_idx.size:
            q = anchors[simple_idx][:, :4]
            hw = np.floor(stroke_w[simple_idx]) * 0.5 + 0.5
            ip = np.roll(q, 1, axis=1)
            iN = np.roll(q, -1, axis=1)
            ax = q[:, :, 0] - ip[:, :, 0]
            ay = q[:, :, 1] - ip[:, :, 1]
            bx = iN[:, :, 0] - q[:, :, 0]
            by = iN[:, :, 1] - q[:, :, 1]
            la = np.hypot(ax, ay)
            lb = np.hypot(bx, by)
            # A corner near the scalar filter's degeneracy/cut-off boundaries
            # is handed to it instead of guessed (np.hypot rounds differently).
            near_deg = np.any((la < 1e-8) | (lb < 1e-8), axis=1)
            valid = (la >= 1e-8) & (lb >= 1e-8)
            c = np.zeros_like(la)
            np.divide(ax * bx + ay * by, la * lb, out=c, where=valid)
            near_cut = (np.any(valid & (np.abs(c + 0.875) < 1e-6), axis=1)
                        | near_deg)
            room = np.zeros_like(c)
            big = valid & (c >= -0.875)
            fac = np.sqrt(np.maximum(
                0.0, (1.0 - c) / np.where(big, 1.0 + c, 1.0)))
            room = np.where(big, hw[:, None] * fac, 0.0)
            need = room + np.roll(room, -1, axis=1)
            run_len = np.hypot(iN[:, :, 0] - q[:, :, 0],
                               iN[:, :, 1] - q[:, :, 1])
            # The scalar filter keeps every vertex when each corner has its
            # axial room; the 1e-6 margin routes borderline corners through it.
            bad = (np.any((need > 0.0) & (run_len < need + 1e-6), axis=1)
                   | near_cut)
            for i in simple_idx[bad]:
                runs_other[int(i)] = self._face_stroke_walk(
                    p[i], int(stroke_w[i]) * 0.5 + 0.5)

        for i in np.flatnonzero(~simple):
            out = self._face_stroke_walk(
                p[i], int(stroke_w[i]) * 0.5 + 0.5)
            if out is None:
                return None
            runs_other[int(i)] = out
        for out in runs_other.values():
            if len(out) > 1024:
                return None

        max_pts = 5 if simple_idx.size else 0
        for out in runs_other.values():
            max_pts = max(max_pts, len(out))
        stroke_xy = np.zeros((n, max(2, max_pts), 2), dtype=np.float32)
        stroke_n = np.zeros(n, dtype=np.int32)
        if simple_idx.size:
            stroke_xy[simple_idx, :5, :] = anchors[simple_idx]
            stroke_n[simple_idx] = 5
        for i, out in runs_other.items():
            stroke_n[i] = len(out)
            for k, (qx, qy) in enumerate(out):
                stroke_xy[i, k, 0] = qx
                stroke_xy[i, k, 1] = qy
        stroke_n[~has_stroke] = 0
        stroke_stride = stroke_xy.shape[1]

        arrays = [
            paths, depths, stroke_xy, stroke_n, vertex_alpha, stroke_rgb,
            stroke_width, fill_rgb, fill_rgb2, grad, fill_alpha,
            show_fill, anim,
        ]
        dtypes = [np.float32, np.float32, np.float32, np.int32, np.float32,
                  np.int32, np.int32, np.int32, np.int32, np.float32,
                  np.float32, np.uint8, np.float32]
        keep = []
        args = [n]
        for arr, dtype in zip(arrays, dtypes):
            arr = np.ascontiguousarray(arr, dtype=dtype)
            keep.append(arr)
            args.append(arr.ctypes.data_as(
                ctypes.POINTER(_CTYPES[dtype])))
        # count, paths, depths, stroke_xy, stroke_stride, stroke_n, ...
        args.insert(4, int(stroke_stride))
        return args, keep

    @_memo_per_sync
    def _batch_dash_ok(self, mob):
        """True when `_send_dash_batch` reproduces a one-cubic dash sender."""
        if type(mob) is not Circle or mob.submobjects:
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        vp = get_viewport()
        if vp is not None and vp.rotation is not None:
            return False
        if len(mob.points) != 4:
            return False
        frgbas = d.get('fill_rgbas')
        if frgbas is not None and len(frgbas):
            try:
                if alpha_max(frgbas) > 0.001:
                    return False
            except Exception:
                return False
        try:
            if alpha_max(mob.stroke_rgbas) <= 0.0:
                return False
        except Exception:
            return False
        return get_stroke_w(mob) > 0.0

    def _send_dash_batch(self, mobs, a=1.0):
        """Vectorised send for a run of stroke-only one-cubic dashes."""
        w, h = self.win_w, self.win_h
        n = len(mobs)
        pts = np.stack([m.points for m in mobs])
        flat3 = pts.reshape(-1, 3)
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx = cx + flat3[:, 0] * scale
            sy = cy - flat3[:, 1] * scale
        else:
            vp = get_viewport()
            sx, sy = vp.project_points(flat3[:, 0], flat3[:, 1], flat3[:, 2],
                                       w, h)
        xy = np.stack([sx, sy], axis=1).reshape(n, 4, 2)
        # same sampling rule as _small_path_chords
        from real_time_manim.render.text.vmobject import (
            STROKE_SAMPLE_STEP_PX, STROKE_STRAIGHT_PX)
        p0 = xy[:, 0]
        p1 = xy[:, 1]
        p2 = xy[:, 2]
        p3 = xy[:, 3]
        chord = np.linalg.norm(p3 - p0, axis=1)
        cpoly = (np.linalg.norm(p1 - p0, axis=1)
                 + np.linalg.norm(p2 - p1, axis=1)
                 + np.linalg.norm(p3 - p2, axis=1))
        with np.errstate(divide='ignore', invalid='ignore'):
            dvx = p3[:, 0] - p0[:, 0]
            dvy = p3[:, 1] - p0[:, 1]
            safe = np.maximum(chord, 1e-9)
            off1 = np.abs(dvx * (p0[:, 1] - p1[:, 1])
                          - (p0[:, 0] - p1[:, 0]) * dvy) / safe
            off2 = np.abs(dvx * (p0[:, 1] - p2[:, 1])
                          - (p0[:, 0] - p2[:, 0]) * dvy) / safe
        zero = chord <= 1e-9
        if np.any(zero):
            off1 = np.where(zero, np.hypot(p1[:, 0] - p0[:, 0],
                                          p1[:, 1] - p0[:, 1]), off1)
            off2 = np.where(zero, np.hypot(p2[:, 0] - p0[:, 0],
                                          p2[:, 1] - p0[:, 1]), off2)
        straight = np.maximum(off1, off2) <= STROKE_STRAIGHT_PX
        est = (cpoly + chord) * 0.5
        segs = np.maximum(8, np.minimum(256, np.ceil(
            est / STROKE_SAMPLE_STEP_PX))).astype(int)
        segs = np.where(straight, 1, segs)
        srgbas = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                           for m in mobs])
        so = np.array([alpha_max(m.stroke_rgbas)
                       for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        px = np.array([self._stroke_width(m) for m in mobs])
        alpha = np.minimum(1.0, so * anim)
        r = np.round(srgbas[:, 0] * 255).astype(np.int64)
        g = np.round(srgbas[:, 1] * 255).astype(np.int64)
        b = np.round(srgbas[:, 2] * 255).astype(np.int64)
        layer_cache = {}
        dll = self.dll
        for i in range(n):
            steps = int(segs[i])
            key = (round(float(px[i]), 9), round(float(alpha[i]), 9))
            layers = layer_cache.get(key)
            if layers is None:
                layers = tuple(self._stroke_layers(float(px[i]),
                                                   float(alpha[i])))
                layer_cache[key] = layers
            ri, gi, bi = int(r[i]), int(g[i]), int(b[i])
            if steps <= 1:
                qx = (float(p0[i, 0]), float(p3[i, 0]))
                qy = (float(p0[i, 1]), float(p3[i, 1]))
            else:
                t = np.linspace(0.0, 1.0, steps + 1)
                u = 1.0 - t
                bx = (u ** 3 * p0[i, 0] + 3 * u ** 2 * t * p1[i, 0]
                      + 3 * u * t ** 2 * p2[i, 0] + t ** 3 * p3[i, 0])
                by = (u ** 3 * p0[i, 1] + 3 * u ** 2 * t * p1[i, 1]
                      + 3 * u * t ** 2 * p2[i, 1] + t ** 3 * p3[i, 1])
                qx = bx.tolist()
                qy = by.tolist()
            for k in range(steps):
                x1, y1 = qx[k], qy[k]
                x2, y2 = qx[k + 1], qy[k + 1]
                for _wd, _al in layers:
                    dll.AddLine(x1, y1, x2, y2, _wd, ri, gi, bi, _al)

    @_memo_per_sync
    def _batch_poly_ok(self, mob):
        """True when a lit `Square` face can use the flat AddPolygon batch."""
        if not isinstance(mob, (Square, Rectangle)) or mob.submobjects:
            return False
        if not getattr(mob, 'shade_in_3d', False):
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        if get_stroke_w(mob) > 0.0:
            return False
        if getattr(mob, 'background_stroke_width', 0):
            return False
        frgbas = d.get('fill_rgbas')
        if frgbas is None or len(frgbas) != 1:
            return False
        if alpha_max(frgbas) <= 0.001:
            return False
        verts = mob.get_vertices()
        return verts is not None and len(verts) == 4

    @staticmethod
    def _unit_normals_batch(v1, v2, tol=1e-6):
        """Vectorised `_unit_normal` for an array of tangent pairs."""
        n = len(v1)
        out = np.zeros((n, 3), dtype=float)
        div1 = np.max(np.abs(v1), axis=1)
        div2 = np.max(np.abs(v2), axis=1)
        both = (div1 == 0.0) & (div2 == 0.0)
        out[both] = (0.0, -1.0, 0.0)
        only2 = (div1 == 0.0) & (div2 != 0.0)
        out[only2] = v2[only2] / div2[only2, None]
        only1 = (div1 != 0.0) & (div2 == 0.0)
        out[only1] = v1[only1] / div1[only1, None]
        bothnz = (div1 != 0.0) & (div2 != 0.0)
        if np.any(bothnz):
            u1 = v1[bothnz] / div1[bothnz, None]
            u2 = v2[bothnz] / div2[bothnz, None]
            cp = np.cross(u1, u2)
            cp_norm = np.sqrt(np.sum(cp * cp, axis=1))
            ok = cp_norm > tol
            idx = np.flatnonzero(bothnz)
            out[idx[ok]] = cp[ok] / cp_norm[ok, None]
            aligned = idx[~ok]
            if len(aligned):
                u = u1[~ok]
                flat = (np.abs(u[:, 0]) < tol) & (np.abs(u[:, 1]) < tol)
                for k, row in enumerate(aligned):
                    if flat[k]:
                        out[row] = (0.0, -1.0, 0.0)
                        continue
                    ux, uy, uz = u[k]
                    cp2 = np.array([-ux * uz, -uy * uz, ux * ux + uy * uy])
                    nn = float(np.sqrt(np.sum(cp2 * cp2)))
                    out[row] = cp2 / nn if nn > 0 else (0.0, -1.0, 0.0)
        only = only1 | only2
        if np.any(only):
            idx = np.flatnonzero(only)
            u = out[idx].copy()
            flat = (np.abs(u[:, 0]) < tol) & (np.abs(u[:, 1]) < tol)
            for k, row in enumerate(idx):
                if flat[k]:
                    out[row] = (0.0, -1.0, 0.0)
                    continue
                ux, uy, uz = u[k]
                cp2 = np.array([-ux * uz, -uy * uz, ux * ux + uy * uy])
                nn = float(np.sqrt(np.sum(cp2 * cp2)))
                out[row] = cp2 / nn if nn > 0 else (0.0, -1.0, 0.0)
        # The `u` fallback for aligned rows still needs the 90-degree turn.
        return out

    def _lit_colors_batch(self, mobs):
        """Per-face `shaded_fill_rgb` for an array of 16-point quads."""
        vp = get_viewport()
        light = getattr(vp, "light_source", None)
        if vp is None or vp.rotation is None or light is None:
            return None
        pts = np.stack([m.points for m in mobs])
        rgbas = np.stack([np.asarray(m.fill_rgbas[0][:3], dtype=float)
                          for m in mobs])
        npts = pts.shape[1]
        end = ((npts - 1) // 6) * 3
        n0 = self._unit_normals_batch(pts[:, 3] - pts[:, 0],
                                      pts[:, npts - 4] - pts[:, 0])
        n1 = self._unit_normals_batch(pts[:, end + 3] - pts[:, end],
                                      pts[:, 3] - pts[:, end])
        light = np.asarray(light, dtype=float)

        def shade(points, normals):
            to_light = light[None, :] - points
            norm = np.linalg.norm(to_light, axis=1)
            good = norm > 1e-12
            unit = np.zeros_like(to_light)
            unit[good] = to_light[good] / norm[good, None]
            d = np.sum(normals * unit, axis=1)
            term = 0.5 * d ** 3
            term = np.where(term < 0.0, term * 0.5, term)
            return rgbas + term[:, None]

        lit = np.clip((shade(pts[:, 0], n0) + shade(pts[:, end], n1)) / 2.0,
                      0.0, 1.0) * 255.0
        return lit.astype(np.int64)

    def _send_polygon_batch(self, mobs, a=1.0):
        """Vectorised AddPolygon send for a run of lit flat Square faces."""
        w, h = self.win_w, self.win_h
        n = len(mobs)
        pts = np.stack([np.asarray(m.get_vertices(), dtype=float)
                        for m in mobs])
        flat3 = pts.reshape(-1, 3)
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx = cx + flat3[:, 0] * scale
            sy = cy - flat3[:, 1] * scale
            cxs = cx + pts[:, :, 0].mean(axis=1) * scale
            cys = cy - pts[:, :, 1].mean(axis=1) * scale
        else:
            vp = get_viewport()
            sx, sy = vp.project_points(flat3[:, 0], flat3[:, 1], flat3[:, 2],
                                       w, h)
            cxs, cys = vp.project_points(pts[:, :, 0].mean(axis=1),
                                         pts[:, :, 1].mean(axis=1),
                                         pts[:, :, 2].mean(axis=1), w, h)
        xy = np.stack([sx, sy], axis=1).astype(np.float32)
        coords = (ctypes.c_float * xy.size).from_buffer_copy(
            np.ascontiguousarray(xy.reshape(-1)))
        fo = np.array([alpha_max(m.fill_rgbas)
                       for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        cols = self._lit_colors_batch(mobs)
        if cols is None:
            cols = np.array([self._fill_color(m) for m in mobs],
                            dtype=np.int64)
        ptr_t = ctypes.POINTER(ctypes.c_float)
        stride = 4 * 2 * 4
        dll = self.dll
        for i in range(n):
            vp_i = ctypes.cast(ctypes.byref(coords, i * stride), ptr_t)
            dll.AddPolygon(
                float(cxs[i]), float(cys[i]),
                int(cols[i, 0]), int(cols[i, 1]), int(cols[i, 2]),
                0, 0, 0, 0.0, 4, vp_i,
                1.0, float(anim[i] * fo[i]), 1)
        try:
            mobs[0].__dict__['_rtm_poly_buffers'] = coords
        except Exception:
            pass

    @_memo_per_sync
    def _batch_arrow_ok(self, mob):
        """True for a plain Arrow with the default filled triangle tip."""
        if type(mob) is not Arrow or len(mob.submobjects) != 1:
            return False
        tip = mob.submobjects[0]
        if type(tip).__name__ != 'ArrowTriangleFilledTip':
            return False
        if tip.submobjects or len(tip.points) != 12:
            return False
        if get_stroke_w(tip) > 0.0:
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        vp = get_viewport()
        if vp is not None and vp.rotation is not None:
            return False
        if getattr(mob, 'background_stroke_width', 0):
            return False
        try:
            if alpha_max(tip.fill_rgbas) <= 0.0:
                return False
        except Exception:
            return False
        return len(mob.points) == 4

    def _send_arrow_batch(self, mobs, a=1.0):
        """Vectorised shaft + default-triangle-tip send for plain Arrows."""
        w, h = self.win_w, self.win_h
        n = len(mobs)
        own = np.stack([m.points for m in mobs])
        s = own[:, 0, :]
        e = own[:, -1, :]
        tips = np.stack([m.submobjects[0].points for m in mobs])
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx1 = cx + s[:, 0] * scale
            sy1 = cy - s[:, 1] * scale
            sx2 = cx + e[:, 0] * scale
            sy2 = cy - e[:, 1] * scale
            tf = tips.reshape(-1, 3)
            tx = cx + tf[:, 0] * scale
            ty = cy - tf[:, 1] * scale
        else:
            vp = get_viewport()
            sx1, sy1 = vp.project_points(s[:, 0], s[:, 1], s[:, 2], w, h)
            sx2, sy2 = vp.project_points(e[:, 0], e[:, 1], e[:, 2], w, h)
            tf = tips.reshape(-1, 3)
            tx, ty = vp.project_points(tf[:, 0], tf[:, 1], tf[:, 2], w, h)
        tip_flat = np.zeros((len(tf), 3), dtype=np.float32)
        tip_flat[:, 0] = tx
        tip_flat[:, 1] = ty
        tip_flat = np.ascontiguousarray(tip_flat.reshape(n, 12, 3))
        coords = (ctypes.c_float * tip_flat.size).from_buffer_copy(
            tip_flat.reshape(-1))
        stroke = np.array([self._stroke_color(m) for m in mobs],
                          dtype=np.int64)
        so = np.array([alpha_max(m.stroke_rgbas)
                       for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        px = np.array([self._stroke_width(m) for m in mobs])
        tip_rgb = np.array([self._fill_color(m.submobjects[0])
                            for m in mobs], dtype=np.int64)
        tip_stroke = np.array([self._stroke_color(m.submobjects[0])
                               for m in mobs], dtype=np.int64)
        tip_fa = np.array([alpha_max(m.submobjects[0].fill_rgbas)
                           for m in mobs])
        ptr_t = ctypes.POINTER(ctypes.c_float)
        stride = 12 * 3 * 4
        layer_cache = {}
        dll = self.dll
        for i in range(n):
            ai = float(anim[i])
            key = (round(float(px[i]), 9), round(ai * float(so[i]), 9))
            layers = layer_cache.get(key)
            if layers is None:
                layers = tuple(self._stroke_layers(float(px[i]),
                                                   ai * float(so[i])))
                layer_cache[key] = layers
            x1, y1 = float(sx1[i]), float(sy1[i])
            x2, y2 = float(sx2[i]), float(sy2[i])
            for _wd, _al in layers:
                dll.AddLine(x1, y1, x2, y2, _wd,
                            int(stroke[i, 0]), int(stroke[i, 1]),
                            int(stroke[i, 2]), _al)
            tp = ctypes.cast(ctypes.byref(coords, i * stride), ptr_t)
            fa = min(1.0, float(tip_fa[i]))
            show_fill = 1 if min(1.0, fa * ai) > 0.01 else 0
            dll.AddBezierPath(
                tp, 12,
                int(tip_stroke[i, 0]), int(tip_stroke[i, 1]),
                int(tip_stroke[i, 2]), 0.0,
                int(tip_rgb[i, 0]), int(tip_rgb[i, 1]), int(tip_rgb[i, 2]),
                fa, 1.0, 0, show_fill, ai,
                int(tip_rgb[i, 0]), int(tip_rgb[i, 1]), int(tip_rgb[i, 2]),
                0.0, 0.0, 0.0, 0.0)
        try:
            mobs[0].__dict__['_rtm_arrow_buffers'] = coords
        except Exception:
            pass

    @_memo_per_sync
    def _batch_square_ok(self, mob):
        """True when a 2D Square/Rectangle can use the flat polygon batch."""
        if not isinstance(mob, (Square, Rectangle)) or mob.submobjects:
            return False
        if getattr(mob, 'shade_in_3d', False):
            return False
        d = mob.__dict__
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        vp = get_viewport()
        if vp is not None and vp.rotation is not None:
            return False
        if getattr(mob, 'background_stroke_width', 0):
            return False
        frgbas = d.get('fill_rgbas')
        if frgbas is not None and len(frgbas) > 1:
            return False
        verts = mob.get_vertices()
        if verts is None or len(verts) != 4:
            return False
        # A BEVEL contour has its own emitter (corner triangles).
        return self._strip_join(mob) != 1

    def _send_square_batch(self, mobs, a=1.0):
        """Vectorised AddPolygon + strip send for 2D Squares/Rectangles."""
        w, h = self.win_w, self.win_h
        n = len(mobs)
        pts = np.stack([np.asarray(m.get_vertices(), dtype=float)
                        for m in mobs])
        flat3 = pts.reshape(-1, 3)
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx = cx + flat3[:, 0] * scale
            sy = cy - flat3[:, 1] * scale
            cxs = cx + pts[:, :, 0].mean(axis=1) * scale
            cys = cy - pts[:, :, 1].mean(axis=1) * scale
        else:
            vp = get_viewport()
            sx, sy = vp.project_points(flat3[:, 0], flat3[:, 1], flat3[:, 2],
                                       w, h)
            cxs, cys = vp.project_points(pts[:, :, 0].mean(axis=1),
                                         pts[:, :, 1].mean(axis=1),
                                         pts[:, :, 2].mean(axis=1), w, h)
        xy = np.stack([sx, sy], axis=1).astype(np.float32).reshape(n, 4, 2)
        # closed strip: append the first vertex again
        loop = np.concatenate([xy, xy[:, :1]], axis=1)
        coords = (ctypes.c_float * loop.size).from_buffer_copy(
            np.ascontiguousarray(loop.reshape(-1)))
        fill = np.array([self._fill_color(m) for m in mobs], dtype=np.int64)
        stroke = np.array([self._stroke_color(m) for m in mobs],
                          dtype=np.int64)
        fo = np.array([alpha_max(m.fill_rgbas)
                       if len(m.fill_rgbas) else 0.0 for m in mobs])
        so = np.array([alpha_max(m.stroke_rgbas)
                       if len(m.stroke_rgbas) else 0.0 for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        px = np.array([self._stroke_width(m) for m in mobs])
        ptr_t = ctypes.POINTER(ctypes.c_float)
        lstride = 5 * 2 * 4
        dll = self.dll
        for i in range(n):
            vp_i = ctypes.cast(ctypes.byref(coords, i * lstride), ptr_t)
            dll.AddPolygon(
                float(cxs[i]), float(cys[i]),
                int(fill[i, 0]), int(fill[i, 1]), int(fill[i, 2]),
                0, 0, 0, 0.0, 4, vp_i,
                1.0, float(anim[i] * fo[i]), 1)
            if so[i] > 0.0 and px[i] > 0.0:
                lp = ctypes.cast(ctypes.byref(coords, i * lstride), ptr_t)
                for _wd, _al in self._stroke_layers(
                        float(px[i]), float(anim[i] * so[i])):
                    dll.AddLineStrip(
                        lp, None, 5, _wd,
                        int(stroke[i, 0]), int(stroke[i, 1]),
                        int(stroke[i, 2]), _al)
        try:
            mobs[0].__dict__['_rtm_square_buffers'] = coords
        except Exception:
            pass

    @_memo_per_sync
    def _batch_dot_ok(self, mob):
        """True when `_send_dot_batch` reproduces `_send_dot` exactly."""
        if not isinstance(mob, Dot) or mob.submobjects:
            return False
        d = mob.__dict__
        _sw = d.get('stroke_width')
        if _sw is not None:
            if isinstance(_sw, (int, float)):
                if float(_sw) > 1e-9:
                    return False
            else:
                try:
                    if float(getattr(_sw, 'max', lambda: _sw)()) > 1e-9:
                        return False
                except Exception:
                    return False
        if ('_transforming' in d or '_rotation_about_point' in d
                or '_vulkan_progress_upper' in d):
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        if d.get('_grow_scale', 1.0) != 1.0 or d.get('_grow_point') is not None:
            return False
        if get_anim_rotation(mob) != 0.0:
            return False
        if get_anim_opacity(mob) <= 0.0:
            return False
        vp = get_viewport()
        if vp is not None and vp.rotation is not None:
            return False
        try:
            fo = alpha_max(mob.fill_rgbas)
        except Exception:
            return False
        return fo > 0.0 and len(mob.points) > 0

    def _send_dot_batch(self, mobs, a=1.0):
        """Vectorised AddCircle send for a run of plain filled Dots."""
        w, h = self.win_w, self.win_h
        n = len(mobs)
        mins = np.empty((n, 2), dtype=float)
        maxs = np.empty((n, 2), dtype=float)
        for i, m in enumerate(mobs):
            pts = m.points
            mins[i] = pts[:, :2].min(axis=0)
            maxs[i] = pts[:, :2].max(axis=0)
        centres = (mins + maxs) / 2.0
        radii = np.minimum(maxs[:, 0] - mins[:, 0],
                           maxs[:, 1] - mins[:, 1]) / 2.0
        affine = affine_frame_map(w, h)
        if affine is not None:
            scale, cx, cy = affine
            sx = cx + centres[:, 0] * scale
            sy = cy - centres[:, 1] * scale
        else:
            vp = get_viewport()
            sx, sy = vp.project_points(centres[:, 0], centres[:, 1],
                                       np.zeros(n), w, h)
        scale_y = h / self._visible_frame_height()
        sr = radii * scale_y
        fo = np.array([min(alpha_max(m.fill_rgbas),
                           float(getattr(m, '_dot_max_opacity', 1.0)))
                       for m in mobs])
        anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        cols = np.array([self._fill_color(m) for m in mobs], dtype=np.int64)
        dll = self.dll
        for i in range(n):
            dll.AddCircle(float(sx[i]), float(sy[i]), float(sr[i]),
                          int(cols[i, 0]), int(cols[i, 1]), int(cols[i, 2]),
                          0, 0, 0, 0.0, 1.0, float(anim[i] * fo[i]))

    def _paint_leaf_frame(self, roots):
        """Compile a direct 2D frame of Line/Circle/quad leaves in one pass.

        Geometry is prepared per type with numpy, but native commands are
        emitted in the original document order, so overlapping mixed leaves
        keep their exact paint order.
        """
        if not roots:
            return False
        # Every batch predicate rejects a mobject with children; check that
        # once before probing each root with three predicates.
        if any(mob.__dict__.get('submobjects') for mob in roots):
            return False
        for mob in roots:
            if (self._batch_line_ok(mob) or self._batch_circle_ok(mob)
                    or self._batch_quad_ok(mob)):
                continue
            return False
        w, h = self.win_w, self.win_h
        kinds = []
        for mob in roots:
            if self._batch_line_ok(mob):
                kinds.append(0)
            elif self._batch_circle_ok(mob):
                kinds.append(1)
            else:
                kinds.append(2)
        if len(set(kinds)) == 1:
            # Homogeneous frames use the specialised run sender (and its
            # replay cache); the mixed compiler would only add overhead.
            return False
        dll = self.dll
        affine = affine_frame_map(w, h)

        def project(xs, ys, zs):
            if affine is not None:
                scale, cx, cy = affine
                return cx + xs * scale, cy - ys * scale
            vp = get_viewport()
            return vp.project_points(xs, ys, zs, w, h)

        line_mobs = [m for m, k in zip(roots, kinds) if k == 0]
        circle_mobs = [m for m, k in zip(roots, kinds) if k == 1]
        quad_mobs = [m for m, k in zip(roots, kinds) if k == 2]
        line_payload = {}
        circle_payload = {}
        quad_payload = {}

        if line_mobs:
            pts = np.stack([m.points for m in line_mobs])
            s, e = pts[:, 0, :], pts[:, -1, :]
            sx1, sy1 = project(s[:, 0], s[:, 1], s[:, 2])
            sx2, sy2 = project(e[:, 0], e[:, 1], e[:, 2])
            rgba = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                             for m in line_mobs])
            so = np.array([alpha_max(m.stroke_rgbas)
                           for m in line_mobs])
            anim = np.array([get_anim_opacity(m) for m in line_mobs])
            px = np.array([get_stroke_w(m) * 0.01
                           * (h / self._unit_frame_height())
                           for m in line_mobs])
            keep = ((np.abs(sx2 - sx1) >= 1e-6)
                    | (np.abs(sy2 - sy1) >= 1e-6)) & (px > 0) & (so > 0)
            layer_cache = {}
            for i, m in enumerate(line_mobs):
                if not keep[i]:
                    line_payload[id(m)] = None
                    continue
                key = (round(float(px[i]), 9),
                       round(float(anim[i] * so[i]), 9))
                layers = layer_cache.get(key)
                if layers is None:
                    layers = tuple(self._stroke_layers(
                        float(px[i]), float(anim[i] * so[i])))
                    layer_cache[key] = layers
                line_payload[id(m)] = (
                    float(sx1[i]), float(sy1[i]),
                    float(sx2[i]), float(sy2[i]), layers,
                    int(round(rgba[i, 0] * 255)),
                    int(round(rgba[i, 1] * 255)),
                    int(round(rgba[i, 2] * 255)))

        if circle_mobs:
            from real_time_manim.render.shapes.primitives import (
                _unit_circle, curve_segments)
            pts_all = np.stack([m.points for m in circle_mobs])
            anchors = pts_all[:, 0::4, :]
            first = pts_all[:, 0, :]
            last = pts_all[:, -1, :]
            closed = ((np.abs(first[:, 0] - last[:, 0]) < 1e-3)
                      & (np.abs(first[:, 1] - last[:, 1]) < 1e-3))
            lo = anchors.min(axis=1)
            hi = anchors.max(axis=1)
            centres = (lo + hi) / 2.0
            d = np.linalg.norm(anchors[:, :, :2] - centres[:, None, :2],
                               axis=2)
            rmin = d.min(axis=1)
            rmax = d.max(axis=1)
            valid = closed & (rmin > 0.0) & (rmax <= rmin * 1.001)
            cubics = pts_all.reshape(len(circle_mobs), -1, 4, 3)[:, :, :, :2]
            t = np.array([0.25, 0.5, 0.75])[:, None]
            u = 1.0 - t
            b = (u ** 3 * cubics[:, :, 0][:, :, None, :]
                 + 3.0 * u ** 2 * t * cubics[:, :, 1][:, :, None, :]
                 + 3.0 * u * t ** 2 * cubics[:, :, 2][:, :, None, :]
                 + t ** 3 * cubics[:, :, 3][:, :, None, :])
            dist = np.linalg.norm(b - centres[:, None, None, :2], axis=3)
            valid &= np.all(
                np.abs(dist - rmin[:, None, None])
                <= rmin[:, None, None] * 0.01, axis=(1, 2))
            if not np.all(valid):
                return False
            radii = np.linalg.norm(pts_all[:, 0, :2] - centres[:, :2], axis=1)
            sx, sy = project(centres[:, 0], centres[:, 1], centres[:, 2])
            scale_y = h / self._visible_frame_height()
            sr = radii * scale_y
            px = np.array([get_stroke_w(m) * 0.01
                           * (h / self._unit_frame_height())
                           for m in circle_mobs])
            srgbas = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                               for m in circle_mobs])
            so = np.array([alpha_max(m.stroke_rgbas)
                           for m in circle_mobs])
            anim = np.array([get_anim_opacity(m) for m in circle_mobs])
            fill_rgb = np.array([self._fill_color(m) for m in circle_mobs],
                                dtype=np.int64)
            fo = np.array([alpha_max(m.fill_rgbas)
                           if len(m.fill_rgbas) else 0.0
                           for m in circle_mobs])
            ptr_t = ctypes.POINTER(ctypes.c_float)
            groups = {}
            for i in range(len(circle_mobs)):
                groups.setdefault(curve_segments(sr[i]), []).append(i)
            pointers = {}
            layer_cache = {}
            for segs, idxs in groups.items():
                cvec, svec = _unit_circle(segs)
                idxs_arr = np.asarray(idxs, dtype=np.intp)
                xy = np.empty((len(idxs), segs + 1, 2), dtype=np.float32)
                xy[:, :, 0] = (sx[idxs_arr, None]
                               + cvec[None, :] * sr[idxs_arr, None])
                xy[:, :, 1] = (sy[idxs_arr, None]
                               - svec[None, :] * sr[idxs_arr, None])
                flat = np.ascontiguousarray(xy.reshape(-1))
                coords = (ctypes.c_float * flat.size).from_buffer_copy(flat)
                stride = (segs + 1) * 2 * 4
                for k, i in enumerate(idxs):
                    pointers[i] = (ctypes.cast(
                        ctypes.byref(coords, k * stride), ptr_t),
                        segs + 1)
            for i, m in enumerate(circle_mobs):
                ai = float(anim[i])
                key = (round(float(px[i]), 9),
                       round(ai * float(so[i]), 9))
                layers = layer_cache.get(key)
                if layers is None:
                    layers = tuple(self._stroke_layers(
                        float(px[i]), ai * float(so[i])))
                    layer_cache[key] = layers
                circle_payload[id(m)] = (
                    float(sx[i]), float(sy[i]), float(sr[i]),
                    int(fill_rgb[i, 0]), int(fill_rgb[i, 1]),
                    int(fill_rgb[i, 2]), ai * float(fo[i]),
                    layers, pointers[i],
                    int(round(srgbas[i, 0] * 255)),
                    int(round(srgbas[i, 1] * 255)),
                    int(round(srgbas[i, 2] * 255)))

        if quad_mobs:
            pts_all = np.stack([m.points for m in quad_mobs])
            flat3 = pts_all.reshape(-1, 3)
            sx, sy = project(flat3[:, 0], flat3[:, 1], flat3[:, 2])
            flat = np.zeros((len(flat3), 3), dtype=np.float32)
            flat[:, 0] = sx
            flat[:, 1] = sy
            flat = np.ascontiguousarray(flat.reshape(len(quad_mobs), 16, 3))
            stroke_idx = np.array([0, 3, 7, 11, 15], dtype=np.intp)
            stroke_xy = np.ascontiguousarray(flat[:, stroke_idx, :2])
            frgbas = np.stack([np.asarray(m.fill_rgbas[0], dtype=float)
                               for m in quad_mobs])
            srgbas = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                               for m in quad_mobs])
            so = np.array([alpha_max(m.stroke_rgbas)
                           for m in quad_mobs])
            anim = np.array([get_anim_opacity(m) for m in quad_mobs])
            fa = frgbas[:, 3]
            fri = np.round(frgbas[:, 0] * 255).astype(np.int64)
            fgi = np.round(frgbas[:, 1] * 255).astype(np.int64)
            fbi = np.round(frgbas[:, 2] * 255).astype(np.int64)
            sri = np.round(srgbas[:, 0] * 255).astype(np.int64)
            sgi = np.round(srgbas[:, 1] * 255).astype(np.int64)
            sbi = np.round(srgbas[:, 2] * 255).astype(np.int64)
            stw = np.array([self._stroke_width(m) for m in quad_mobs])
            stroke_w = np.where(stw > 0, np.maximum(1.0, stw), 0.0)
            fill_alpha = np.minimum(1.0, fa)
            show_fill = np.minimum(1.0, fa * anim) > 0.01
            alphas = np.minimum(1.0, so * anim)
            do_stroke = (alphas > 0.01) & (stw > 0)
            coords_fill = (ctypes.c_float * flat.size).from_buffer_copy(
                np.ascontiguousarray(flat.reshape(-1)))
            coords_stroke = (ctypes.c_float * stroke_xy.size).from_buffer_copy(
                np.ascontiguousarray(stroke_xy.reshape(-1)))
            alph = np.repeat(alphas.astype(np.float32)[:, None], 5, axis=1)
            alphas_ct = (ctypes.c_float * alph.size).from_buffer_copy(
                np.ascontiguousarray(alph.reshape(-1)))
            ptr_t = ctypes.POINTER(ctypes.c_float)
            for i, m in enumerate(quad_mobs):
                fp = ctypes.cast(ctypes.byref(coords_fill, i * 16 * 3 * 4),
                                 ptr_t)
                sp = ctypes.cast(ctypes.byref(coords_stroke,
                                              i * 5 * 2 * 4), ptr_t)
                ap = ctypes.cast(ctypes.byref(alphas_ct, i * 5 * 4), ptr_t)
                quad_payload[id(m)] = (
                    fp, int(sri[i]), int(sgi[i]), int(sbi[i]),
                    float(stroke_w[i]), int(fri[i]), int(fgi[i]),
                    int(fbi[i]), float(fill_alpha[i]),
                    1 if show_fill[i] else 0, float(anim[i]),
                    sp, ap, bool(do_stroke[i]), float(stw[i]))

        for mob, kind in zip(roots, kinds):
            if kind == 0:
                payload = line_payload.get(id(mob))
                if payload is not None:
                    x1, y1, x2, y2, layers, ri, gi, bi = payload
                    for _wd, _al in layers:
                        dll.AddLine(x1, y1, x2, y2, _wd, ri, gi, bi, _al)
            elif kind == 1:
                payload = circle_payload.get(id(mob))
                sx0, sy0, sr0, fr, fg, fb, fa0, layers, ptr_info, ri, gi, bi = payload
                dll.AddCircle(sx0, sy0, sr0, fr, fg, fb,
                              0, 0, 0, 0.0, 1.0, fa0)
                ptr, count = ptr_info
                for _wd, _al in layers:
                    dll.AddLineStrip(ptr, None, count, _wd, ri, gi, bi, _al)
            else:
                (fp, sri, sgi, sbi, swd, fri, fgi, fbi, fa0, show,
                 ai, sp, ap, do_stroke, strip_px) = quad_payload[id(mob)]
                dll.AddBezierPath(
                    fp, 16, sri, sgi, sbi, swd,
                    fri, fgi, fbi, fa0,
                    1.0, 0, show, ai,
                    fri, fgi, fbi, 0.0, 0.0, 0.0, 0.0)
                if do_stroke:
                    add_line_strip(dll, sp, ap, 5, strip_px,
                                   sri, sgi, sbi, 1.0)
        return True

    def _try_nonoverlap_batch(self, roots):
        """Batch a mixed frame when every leaf's screen box is disjoint.

        Paint order is only observable where primitives overlap.  A grid of
        separate Line/Circle/quad leaves (a very common dense layout) can
        therefore be sent per primitive type even though the types interleave,
        which is what the continuity-based run batcher cannot do.
        """
        if not roots:
            return False
        # A root with children (Text, VGroup, ...) can never take this leaf
        # batch; reject before `_leaf_kind` runs its six predicates on every
        # root (10 Text roots paid ~60 memo calls/frame here).
        if any(mob.__dict__.get('submobjects') for mob in roots):
            return False
        affine = affine_frame_map(self.win_w, self.win_h)
        if affine is None:
            return False
        n = len(roots)
        # Eligibility first, boxes second.  One root that cannot take the
        # ordered path (a Text, a group, an unsupported leaf) rejects the whole
        # frame, and then every box below is thrown away -- a dense scene that
        # ends in a caption used to pay 2 boxes per circle for a batch it never
        # took (~4 ms on an 800-circle frame).  The two membership tests are
        # pure Python and far cheaper than the numpy they guard.
        kinds = [self._leaf_kind(mob) for mob in roots]
        if min(kinds) < 0:
            return False
        # One stack + two reductions instead of 2 numpy calls per root: the
        # per-root `pts[:, :2].min(axis=0)` was ~5 us of interpreter overhead
        # for a 32x3 array.  Mixed kinds have different point counts, so the
        # stack only applies when they agree.
        counts = {len(mob.points) for mob in roots}
        if len(counts) == 1:
            boxes = np.stack([mob.points for mob in roots])[:, :, :2]
            mins = boxes.min(axis=1)
            maxs = boxes.max(axis=1)
        else:
            mins = np.array([mob.points[:, :2].min(axis=0) for mob in roots])
            maxs = np.array([mob.points[:, :2].max(axis=0) for mob in roots])
        scale, ax, ay = affine
        x0 = ax + mins[:, 0] * scale
        x1 = ax + maxs[:, 0] * scale
        y0 = ay - maxs[:, 1] * scale
        y1 = ay - mins[:, 1] * scale
        order = np.argsort(x0)
        xs0, xs1 = x0[order], x1[order]
        ys0, ys1 = y0[order], y1[order]
        for k in range(n):
            j = k + 1
            while j < n and xs0[j] <= xs1[k] + 0.5:
                if ys0[j] <= ys1[k] + 0.5 and ys0[k] <= ys1[j] + 0.5:
                    return False
                j += 1
        for kind, send in ((0, self._send_line_batch),
                           (1, self._send_circle_batch),
                           (3, self._send_dot_batch),
                           (5, self._send_arrow_batch),
                           (4, self._send_square_batch),
                           (2, self._send_quad_batch)):
            group = [m for m, k in zip(roots, kinds) if k == kind]
            if group:
                send(group)
        return True

    def _fast_leaf(self, mob, a, w, h, rot, parent_offset):
        """Send a plain full-progress leaf without the generic dispatch chain.

        Returns True when it painted.  The caller guarantees direct paint (no
        depth/z queue), no transform, no text and no children, so the long
        subclass chain below can only land in the same sender.
        """
        d = mob.__dict__
        if '_vulkan_progress_upper' in d:
            return False
        if float(d.get('_vulkan_progress', 1.0)) < 1.0:
            return False
        try:
            if isinstance(mob, Circle) and not isinstance(mob, Dot):
                rgbas = getattr(mob, 'fill_rgbas', None)
                if rgbas is not None and len(rgbas) > 1:
                    return False
                vp = get_viewport()
                if vp is not None and vp.rotation is not None:
                    return False
                if self._circle_round_radius(mob) is None:
                    # An open circle arc (a dash segment, a partial sweep)
                    # takes the point path, exactly like the Circle branch in
                    # _send_impl.
                    return self._cached_vmobject_leaf(
                        mob, a, w, h, rot, parent_offset)
                self._send_circle(mob, a, w, h, -rot, parent_offset)
                return True
            if isinstance(mob, Line) and not isinstance(mob, (Arrow, DashedLine)):
                if not self._path_is_a_straight_cubic(mob):
                    return False
                self._send_line(mob, a, w, h, -rot, parent_offset)
                return True
            if isinstance(mob, Arc) and not isinstance(mob, Circle):
                try:
                    arc_fill = alpha_max(mob.fill_rgbas)
                except Exception:
                    arc_fill = 0.0
                if arc_fill > 0.0:
                    return self._cached_vmobject_leaf(
                        mob, a, w, h, rot, parent_offset)
                sig = self._leaf_state(mob, a, w, h, rot, parent_offset) + (
                    id(self.dll),
                    getattr(mob, 'radius', None),
                    getattr(mob, 'start_angle', None),
                    getattr(mob, 'angle', None),
                )
                return self._cached_sender_leaf(
                    mob, sig,
                    lambda: self._send_arc(mob, a, w, h, -rot,
                                           parent_offset))
            if isinstance(mob, (Polygon, Polygram)):
                sig = self._leaf_state(mob, a, w, h, rot, parent_offset) + (
                    id(self.dll),)
                verts = mob.get_vertices()
                too_many = (verts is not None
                            and len(verts) > NATIVE_MAX_POLYGON_VERTS)
                # Same open-ring guard the Square/Rectangle dispatch applies:
                # the leaf fast path used to ship untagged partial cuts to
                # `_send_polygon`, which closed them into the diagonal again.
                flat_poly = (self._edges_are_straight(mob.points)
                             and not self._ring_is_untracked_open(mob))
                if (too_many or fill_gradient_stops(mob) is not None
                        or not flat_poly):
                    send = lambda: self._send_vmobject(
                        mob, a, w, h, parent_offset, rot)
                else:
                    send = lambda: self._send_polygon(
                        mob, verts, a, rot_override=-rot,
                        parent_offset=parent_offset)
                return self._cached_sender_leaf(mob, sig, send)
            if isinstance(mob, PMobject):
                sig = self._leaf_state(mob, a, w, h, rot,
                                       parent_offset) + (id(self.dll),)
                return self._cached_sender_leaf(
                    mob, sig,
                    lambda: self._send_point_cloud(
                        mob, a, w, h, rot=-rot,
                        parent_offset=parent_offset))
            if (isinstance(mob, VMobject)
                    and not isinstance(mob, (Circle, Line, Square, Rectangle,
                                             Ellipse, Dot, Arc, Polygon,
                                             Polygram, Arrow, DashedLine,
                                             Point, MathTexPart))):
                # Plain VMobject and simple VMobject subclasses (a Surface's
                # ThreeDVMobject faces, vectorized points) all end in
                # `_send_vmobject` in the generic chain.
                return self._cached_vmobject_leaf(
                    mob, a, w, h, rot, parent_offset)
        except Exception:
            return False
        return False

    def _paint_order(self, items):
        """Sibling paint order; the collection pass skips the depth sort.

        While a queue is open every leaf is re-sorted against every other leaf
        of the frame anyway, so sorting the siblings here would only repeat
        that work -- and the collection index (what the queue tie-breaks on)
        must stay the original one either way.  A live ``enumerate`` is enough
        (every caller only iterates), and on a 9,800-cell Surface it saves
        9,800 two-tuples per frame.
        """
        if getattr(self, "_paint_queue", None) is not None:
            return enumerate(items)
        return depth_order(items)

    def _send_arrow_children(self, mob, a, rot, parent_offset, is_text,
                             parent_transforming, skip_tip):
        """Draw an ``Arrow``'s other descendants (label, start tip, ...).

        ``_send_arrow`` paints the shaft AND ``mob.tip``; the end tip therefore
        has to be skipped here or a straight arrow draws its head twice.  A
        wave/Homotopy bends the shaft, which sends the arrow down the point
        path instead, and ``mob.tip`` is then NOT drawn -- skipping it anyway
        made the head vanish for the whole wave (issue #93).  The transforming
        branch used to return before this walk as well, so a ``DoubleArrow``
        lost its start tip under any transform and a ``LabeledArrow`` lost its
        label.
        """
        arrow_tip = getattr(mob, "tip", None) if skip_tip else None
        for _i, _sub in depth_order(mob.submobjects):
            if _sub is arrow_tip:
                continue
            self._dbg_arrow(_sub, "walk", parent_transforming)
            # `_send_arrow` lends the grow state to the tip itself; a Label or
            # a start tip drawn here needs the same loan or it stays full size
            # while the shaft grows.
            need_gs, need_gp = lend_grow(mob, _sub)
            self._send(_sub, rot, parent_alpha=a,
                       parent_offset=parent_offset,
                       parent_transforming=parent_transforming,
                       parent_is_text=is_text)
            release_grow(getattr(self, '_paint_queue', None), _sub,
                         need_gs, need_gp)

    @staticmethod
    def _camera_image_prefixes(cam, roots):
        """Indices of the roots that display the camera's own pixel array.

        ``ImageMobjectFromCamera.get_pixel_array()`` returns
        ``scene.camera.pixel_array`` **live** (manim
        ``image_mobject.py:336``), and manim's renderer walks
        ``camera.capture_mobjects(list(scene.mobjects))`` in list order, so by
        the time it reaches such an image the array already holds the
        background plus everything drawn before it: the image is a copy of the
        scene as drawn so far.

        RTM draws vectors on the GPU and never writes that array
        (``_rasterise_custom_camera`` explicitly exempts a plain ``Camera``),
        so ``send_image`` uploaded the cleared background -- black, invisible.
        Measured on ImagesAndSvg (report R10-5): 2172 px of CE content missing,
        three blobs whose bboxes map back onto the swatch / badge / quad
        through ``from_camera``'s box, and one unchanged texture key for all 19
        visible frames under ``RTM_TEX_DEBUG``.
        """
        if cam is None:
            return {}
        live = getattr(cam, "pixel_array", None)
        if live is None:
            return {}
        out = set()
        for i, mob in enumerate(roots):
            if not isinstance(mob, AbstractImageMobject):
                continue
            getter = getattr(mob, "get_pixel_array", None)
            if getter is None:
                continue
            try:
                if getter() is live:
                    out.add(i)
            except Exception:
                continue
        return out

    def _dbg_arrow(self, mob, where, parent_transforming):
        """Env-gated trace of which Arrow branch ran (R10-6 diagnosis only).

        Set ``RTM_ARROW_DEBUG=<path>`` to append one line per Arrow dispatch:
        which branch took it, the transform/progress flags, and whether it is a
        double-headed arrow.  No-op when the variable is absent.
        """
        try:
            import os
            path = os.environ.get("RTM_ARROW_DEBUG")
            if not path:
                return
            st = getattr(mob, "start_tip", None)
            has_start = bool(st is not None and st in mob)
            subs = [type(s).__name__ for s in getattr(mob, "submobjects", [])]
            try:
                from real_time_manim.state import get_anim_opacity as _gao
                ao = _gao(mob)
            except Exception:
                ao = "<n/a>"
            fo = getattr(mob, "fill_opacity", "<n/a>")
            try:
                fra = alpha_max(mob.fill_rgbas)
            except Exception:
                fra = "<n/a>"
            hb = hasattr(mob, "_vulkan_progress_upper")
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(
                    "%s where=%s transforming=%s parent=%s progress=%s "
                    "has_start_tip=%s subs=%s anim_op=%s fill_op=%s "
                    "fo_rgbas=%s has_bounds=%s\n"
                    % (type(mob).__name__, where,
                       getattr(mob, "_transforming", None), parent_transforming,
                       getattr(mob, "_vulkan_progress", 1.0), has_start, subs,
                       ao, fo, fra, hb))
        except Exception:
            pass

    @staticmethod
    def _dbg_emit(tag, text):
        """Env-gated free-form emission log (R10-6 diagnosis)."""
        try:
            import os
            path = os.environ.get("RTM_ARROW_DEBUG")
            if not path:
                return
            with open(path, "a", encoding="utf-8") as fh:
                fh.write("%s %s\n" % (tag, text))
        except Exception:
            pass

    @staticmethod
    def _rasterise_camera_prefix(cam, roots, upto):
        """Replay ``roots[:upto]`` into the camera array, exactly as CE had it.

        CE reaches that array mid-``capture_mobjects``; this reproduces the
        state it saw: clear to the background, then draw only the roots that
        precede the image.  A root that comes *after* it must stay out -- that
        is what makes the copy a prefix and not the whole frame.
        """
        try:
            reset = getattr(cam, "reset", None)
            if callable(reset):
                reset()
            cam.capture_mobjects(list(roots[:upto]))
            return True
        except Exception:
            return False

    def _glyph_baseline(self, mob):
        """Approximate the x-height baseline of a Text from its glyph bottoms.

        Descender glyphs (g/p/j/y/q...) are the minority of deepest bottoms;
        the shallow half of letter bottoms cluster on the typographic baseline.

        Returns ``None`` for a multi-line Text -- the whole baseline heuristic
        assumes ONE visual line of words ("same-font words sharing a center
        after arrange() fall onto one baseline"), and applying it to a tall
        block moves the entire block: measured on ``FlagMappingScene``'s
        20-line body it produced dy = -2.55 units (-153 px), so most of the
        block was drawn below the frame (glyph first points out to y=600 in a
        480 px window, d(last) -1.59).  A tall block is detected by comparing
        its height with its tallest glyph, which is scale-free.
        """
        bottoms = []
        glyph_heights = []
        stack = list(getattr(mob, 'submobjects', []))
        while stack:
            s = stack.pop()
            pts = getattr(s, 'points', None)
            if pts is not None and len(pts):
                bottoms.append(float(pts[:, 1].min()))
                glyph_heights.append(float(pts[:, 1].max() - pts[:, 1].min()))
            if getattr(s, 'submobjects', None):
                stack.extend(s.submobjects)
        if not bottoms:
            return None
        tallest = max(glyph_heights) if glyph_heights else 0.0
        if tallest > 0.0:
            try:
                if float(mob.height) > 2.2 * tallest:
                    return None
            except Exception:
                pass
        bottoms.sort()
        n = len(bottoms)
        shallow = bottoms[max(0, int(n * 0.5)):]
        return float(np.median(shallow))

    def _text_baseline_dy(self, mob):
        """Approach A: the vertical (manim-unit) offset that moves this Text's
        typographic baseline to ``center_y - ascent/2``, independent of its
        bounding box (which manim pads downward by descender depth).

        Clean words (no descenders) return ~0 and stay put; descender-heavy
        words are lowered, so same-font words sharing a center after arrange()
        fall onto one baseline.  Applied as a draw-time offset — the mobject's
        points are never mutated, so it cannot cause positional jitter.
        """
        base = self._glyph_baseline(mob)
        if base is None:
            return 0.0
        try:
            center = mob.get_center()[1]
        except Exception:
            return 0.0
        try:
            top = float(np.max([
                s.points[:, 1].max()
                for s in mob.family_members_with_points()
                if s.points is not None and len(s.points)
            ]))
        except Exception:
            return 0.0
        if top - base <= 1e-6:
            return 0.0
        dy = (center - (top - base) / 2.0) - base
        return dy if abs(dy) > 1e-9 else 0.0

    def _text_row_ids(self, scene, skip_ids=None):
        """Return ids of visible, same-font Text roots that sit on one visual
        line (vertical spans overlap) with at least one other such word.

        Only multi-word lines need baseline alignment — isolated words and
        titles are deliberately excluded so the offset never moves them.
        """
        roots = []
        for mob in scene.mobjects:
            if skip_ids and id(mob) in skip_ids:
                continue
            if not isinstance(mob, Text) or not getattr(mob, 'submobjects', None):
                continue
            if get_anim_opacity(mob) < 0.5:
                continue
            try:
                font_size = mob._font_size
            except Exception:
                continue
            # `get_bottom`/`get_top` each walk the whole boundary (and rebuild
            # it per dimension); one `path_extent` gives the same min/max y
            # exactly -- see render/util.py.
            ext = path_extent(mob)
            if ext is not None:
                bottom, top = ext[0][1], ext[1][1]
            else:
                try:
                    bottom = mob.get_bottom()[1]
                    top = mob.get_top()[1]
                except Exception:
                    continue
            roots.append({'id': id(mob), 'font': font_size,
                          'b': bottom, 't': top})
        ids = set()
        for i in range(len(roots)):
            for j in range(i + 1, len(roots)):
                a, b = roots[i], roots[j]
                if a['font'] == b['font'] and a['b'] < b['t'] and b['b'] < a['t']:
                    ids.add(a['id'])
                    ids.add(b['id'])
        return ids

    def _text_baseline_for(self, mob):
        """The draw-time baseline offset for this Text -- decided ONCE.

        ``_text_row_ids`` rebuilds the "same-font words on one visual line"
        set from ``scene.mobjects`` every frame, and a row-mate enters that
        list whenever ITS animation starts.  So row membership is not a
        property of the word, it is a property of the clock: re-reading it
        moves words that are already standing still.

        Measured on ``MatchersAndBooleanOps``: only ``highlight me`` is a Text
        root for frames 1-36, so its row is empty and it is drawn unshifted;
        the frame ``cross me out`` joins ``scene.mobjects`` the two overlap on
        one line, the row forms, and the offset landed in that same frame --
        the word jumped 6 px (0.0451 units) mid-scene and then sat 7 px away
        from where CE draws it (CE applies no such shift at all, so the
        unshifted pose was the correct one).  A word may never move after it
        has been drawn, hence the verdict -- a zero included -- is cached on
        the first frame the word is drawn at rest.

        * at rest (``opacity >= 0.95``): decide from the row as it exists
          right now, cache it, and never look again.  Words animated together
          therefore still line up, and the isolated-text / single-line case
          caches ``0.0`` so a title is never disturbed.
        * mid-fade / mid-scale: the geometry is transient, so ``0.0`` is
          returned WITHOUT caching -- retry on a later frame instead of
          locking in a verdict taken from a pose that never repeats.
        """
        dy = getattr(mob, '_baseline_dy', None)
        if dy is not None:
            return dy
        if get_anim_opacity(mob) < 0.95:
            return 0.0
        in_row = id(mob) in getattr(self, '_row_text_ids', ())
        dy = self._text_baseline_dy(mob) if in_row else 0.0
        mob._baseline_dy = dy
        return dy

    def _path_is_a_straight_cubic(self, mob):
        """True when the path is still ONE straight cubic.

        `_send_line` / `_send_dashed_line` / `_send_arrow` all assume that: they
        stroke ``points[0] -> points[-1]`` (plus, for an Arrow, the tip).  But
        ``become()`` swaps a mobject's points without changing its class, so a
        ``Line`` or ``Arrow`` that became a closed curve kept its branch -- and
        on a closed path the two endpoints coincide, so ``Line.become(Circle())``
        drew NOTHING at all while CE drew the circle (measured against CE:
        mean|diff| 0.67, RTM's frame blank; ``Arrow.become(Circle())`` left a
        stray shaft fragment, 0.75).  A ``Line(path_arc=...)`` is curved for the
        same reason and belongs on the point path too.
        """
        try:
            pts = mob.points
        except Exception:
            return False
        return (pts is not None and len(pts) == 4
                and self._edges_are_straight(pts))

    def _dot_path_is_round(self, mob):
        """True when a Dot's points still form one circle.

        `_send_dot` strokes a filled disc from the mobject's own point box, so a
        ``Dot`` that ``become``-ed a Square kept its branch and drew nothing at
        all -- the Square's style is stroke-only and the disc sender is
        fill-only (measured against CE: mean|diff| 0.97, RTM's frame blank).
        """
        try:
            pts = mob.points
        except Exception:
            return False
        if pts is None or len(pts) < 4:
            return False
        anchors = np.asarray(pts, dtype=float)[0::4]
        lo, hi = anchors.min(axis=0), anchors.max(axis=0)
        c = (lo + hi) / 2.0
        d = np.linalg.norm(anchors[:, :2] - c[:2], axis=1)
        if len(d) == 0 or float(d.min()) <= 0.0 or float(d.max()) > float(d.min()) * 1.001:
            return False
        return self._points_hug_circle(pts, c[:2], float(d.min()))

    @staticmethod
    def _ring_is_untracked_open(mob):
        """True when the path is open but nothing tags it as such.

        ``pointwise_become_partial`` run OUTSIDE a tracked ShowPartial
        (``AnimatedBoundary``'s per-frame updater being the motivating case)
        cuts the anchors so they no longer return to the first point, yet
        leaves neither ``_vulkan_progress`` nor ``_vulkan_points_partial``
        behind.  The polygon-family senders close whatever ring they are
        handed, so such a cut gains a spurious chord from the pen's free end
        back to the start -- the diagonal that slashed across
        AnimatedBoundary's framebox.  Only the point path may draw it.
        A tracked cut (``Create``/``Write``) carries ``_vulkan_progress`` and
        keeps the polygon path, which rebuilds the cut prefix open itself.
        """
        try:
            p = mob.points
            if len(p) < 2:
                return False
            # A multi-subpath array (`Polygram` vertex groups joined by
            # `jump_to`) opens structurally, and Square itself IS-A Polygram
            # in manim -- class checks cannot separate the two cases.  The
            # sender closes EACH group, which is the wanted shape (manim's
            # own fill closes every subpath).  Only a single-path cut -- one
            # continuous stroke severed so its last point no longer meets
            # its first -- is the chord bug.
            for i in range(0, len(p) - 4, 4):
                if (abs(p[i + 3][0] - p[i + 4][0]) > 1e-4
                        or abs(p[i + 3][1] - p[i + 4][1]) > 1e-4):
                    return False
            return (getattr(mob, "_vulkan_progress", None) is None
                    and not (abs(p[0][0] - p[-1][0]) < 1e-4
                             and abs(p[0][1] - p[-1][1]) < 1e-4))
        except Exception:
            return False

    @staticmethod
    def _edges_are_straight(pts):
        """True when every closed cubic-bezier edge keeps its two control
        points collinear with the chord between its anchors (i.e. the edges
        are straight segments, as for an axis-aligned or merely rotated quad).
        Any non-affine warp (e.g. Homotopy y += A*sin(x)) bends a control point
        off the chord, giving a non-zero perpendicular deviation, so the edge
        is a curve and must be rendered as a bezier path."""
        n = len(pts)
        if n < 4:
            return True
        # Straight segments have control points exactly collinear (dev ~ 0.0);
        # even a faint Homotopy warp yields dev >= ~1e-3.  1e-4 cleanly splits.
        TOL = 1e-4
        for i in range(0, n, 4):
            if i + 3 >= n:
                break
            p0 = pts[i][:2]
            p3 = pts[i + 3][:2]
            cx = p3[0] - p0[0]
            cy = p3[1] - p0[1]
            L2 = cx * cx + cy * cy
            if L2 <= 0.0:
                continue
            for c in (pts[i + 1][:2], pts[i + 2][:2]):
                vx = c[0] - p0[0]
                vy = c[1] - p0[1]
                cross = vx * cy - vy * cx
                dist = abs(cross) / (L2 ** 0.5)
                if dist > TOL:
                    return False
        return True

    def _send(self, *args, **kwargs):
        """Entry point: guard against a container that iterates itself.

        The real fix is ``container_subs`` (iterate ``submobjects``); this keeps a
        future mistake from turning into a RecursionError.
        """
        stack = getattr(self, '_send_stack', None)
        if stack is None:
            stack = self._send_stack = set()
        key = id(args[0]) if args else None
        # CE's flattened family keeps only the last occurrence of a shared
        # member; sync() passes the ids that belong to a later root.
        skip = getattr(self, '_skip_family_ids', None)
        if skip and key in skip:
            return
        if key in stack:
            return
        stack.add(key)
        try:
            return self._send_in_fixed_orientation(args, kwargs)
        finally:
            stack.discard(key)

    def _send_in_fixed_orientation(self, args, kwargs):
        """Draw a fixed-orientation mobject with CE's *unrotated* rule.

        ``ThreeDCamera.add_fixed_orientation_mobjects`` keeps a label facing the
        camera while its centre stays in 3D: CE translates the RAW points by
        ``project_point(center) - center`` (``three_d_camera.py:356-370``), so
        the glyphs are drawn at their 2D shape and only their centre moves.
        The senders have no such branch -- ``Viewport.project`` rotates every
        point -- so the wiki's ``01b-三维基本体进阶-arrow3d.mp4`` tip label came
        out skewed with the camera ("文字动画错误").

        Swapping in the viewport ``camera_state.fixed_orientation_viewport``
        derives for this mobject makes every ``manim_to_screen`` call inside the
        senders land on CE's numbers.  Measured on that clip at f0 (the first
        48 frames are static): the label block is 44 px tall in CE and 76 px
        tall in RTM, while the derived viewport predicts 44 px at y 366..410
        against CE's ink at y 364..408 and the old projection predicts
        351..427 -- exactly RTM's own 352..428.

        The swap is narrowly gated so nothing else moves: it needs a frame
        viewport that actually carries a 3D rotation (outside one, CE's own
        rule is the identity) and a mobject the camera registered.
        """
        mob = args[0] if args else None
        run = self.__dict__.get('_face_run')
        if run and (mob is None or not self._batch_face_ok(mob)):
            # The run's packed points belong to the frame viewport; a different
            # mobject (or a fixed-orientation swap below) must not paint in
            # front of it.
            self._face_run_flush()
        if mob is None:
            return self._send_impl(*args, **kwargs)
        vp = get_viewport()
        # The FRAME viewport is the one that carries the rotation; a derived
        # (already unrotated) one remembers where it came from, so a member
        # anchored by a *different* center function re-derives from the frame
        # instead of compounding on its parent's anchor.
        frame = getattr(vp, "base", None) if vp is not None else None
        scope = frame if frame is not None else vp
        table = getattr(scope, "fixed_orientation", None) if scope is not None else None
        if not table or scope.rotation is None:
            return self._send_impl(*args, **kwargs)
        func = table.get(id(mob))
        if func is None:
            return self._send_impl(*args, **kwargs)
        if getattr(vp, "active_func", None) is func:
            # Already inside this anchor: a family shares ONE center function
            # (three_d_camera.py:415), so every member must keep the viewport
            # their root derived -- recomputing per child would compound.
            return self._send_impl(*args, **kwargs)
        try:
            center = func()
        except Exception:                          # pragma: no cover - defensive
            return self._send_impl(*args, **kwargs)
        derived = fixed_orientation_viewport(scope, self.win_w, self.win_h,
                                             center, func)
        if derived is None:
            return self._send_impl(*args, **kwargs)
        set_viewport(derived)
        try:
            return self._send_impl(*args, **kwargs)
        finally:
            set_viewport(vp)

    @staticmethod
    def _paint_as_unit(mob):
        """Does ``_send_impl`` paint ``mob`` in one go instead of recursing?

        Three cases, matching the dispatch below exactly:

        * at most one point-bearing member in the *whole* subtree -- the
          paint is that member, so grouping cannot differ from CE's sort;
        * a non-``VGroup`` parent that carries points of its own (``Arrow``,
          a ``Rectangle`` holding its SampleSpace dividers, ...): it paints
          itself first and walks its children afterwards, so splitting it
          would leave the parent in front of its own children, out of depth
          order -- the subtree stays one unit.  ``Text`` lands here too: it
          has no points itself but paints its glyphs from ``_letter_alphas``
          in a single call, so its characters must stay inside that path;
        * ``VGroup`` / ``Group`` / ``MathTexPart`` only *dispatch* their
          children -- and so does a container with no points of its own
          (``Graph``, ``MathTex``, both reached via the dispatcher walk in
          ``_send_impl``).  Walking them lets every leaf take its own place
          in the frame-wide depth sort.

        The "lone member" test must scan the WHOLE family, not the direct
        children: PolyhedraShowcase's ``solids`` VGroup holds six Polyhedrons
        -- VGroups with no points of their own -- so
        ``any(sub.has_points() for sub in subs)`` was False, the whole scene
        became ONE unit painted in document order, and over 35 members came
        out inverted against CE (two ConvexHull3D faces blending with the
        wrong one in front).  The same gap kept each polyhedron's ``Graph`` a unit,
        painting all of its cells and edges at the graph's centre key.
        """
        if len(mob.family_members_with_points()) <= 1:
            return True
        if isinstance(mob, (VGroup, Group, MathTexPart)):
            return False
        if isinstance(mob, Text) or getattr(mob, '_is_text', False):
            return True
        return bool(mob.has_points())

    def _send_impl(self, mob, angle=0.0, parent_alpha=1.0, parent_offset=None, parent_transforming=False, parent_is_text=False, _skip_children=False, _batch=None):
        if getattr(type(mob), '_rtm_mesh_skip', False):
            # MeshMobject: MLWindow.sync already submitted its geometry to the
            # native depth mesh; painting its vertices as a path would be wrong.
            return
        w, h = self.win_w, self.win_h
        own_alpha = get_anim_opacity(mob)
        a = parent_alpha * own_alpha
        if a <= 0:
            return

        # `VMobject.set_background_stroke` paints a wider stroke BEHIND the
        # normal one (manim's cairo renderer strokes background_stroke_rgbas
        # first).  RTM ignored the background_* arrays completely: a red
        # 24-px background stroke on a blue Square looked identical to no
        # background stroke, while CE differs by 196/255.  Draw the same
        # mobject once with the background stroke arrays (fill suppressed)
        # before the normal pass.  Leaf-only, so a container's children still
        # get their own background pass and nothing is painted twice.
        _bg_w = getattr(mob, 'background_stroke_width', 0) or 0
        _bg_rgbas = getattr(mob, 'background_stroke_rgbas', None)
        if (_bg_w > 0 and _bg_rgbas is not None and len(_bg_rgbas) > 0
                and not getattr(self, '_rtm_in_bg_stroke', False)
                and not getattr(mob, 'submobjects', None)):
            _saved = (mob.stroke_width, mob.stroke_rgbas, mob.fill_rgbas)
            try:
                mob.stroke_width = _bg_w
                mob.stroke_rgbas = _bg_rgbas
                try:
                    _f = mob.fill_rgbas
                    if _f is not None and len(_f) > 0:
                        _f = _f.copy()
                        _f[:, 3] = 0.0
                        mob.fill_rgbas = _f
                except Exception:
                    pass
                self._rtm_in_bg_stroke = True
                self._send_impl(mob, angle, parent_alpha=parent_alpha,
                                parent_offset=parent_offset,
                                parent_transforming=parent_transforming,
                                parent_is_text=parent_is_text,
                                _skip_children=True)
            finally:
                self._rtm_in_bg_stroke = False
                mob.stroke_width, mob.stroke_rgbas, mob.fill_rgbas = _saved

        # Collection pass (see _PaintQueue): record what this subtree would
        # paint, in its own depth order, instead of painting it now.  Only the
        # nodes that paint themselves as a unit land here; a VGroup container
        # falls through to its branch below and is walked, so its leaves are
        # queued individually and can interleave with the other roots'.
        collect = getattr(self, '_paint_queue', None)
        if (collect is not None and self._paint_as_unit(mob)
                and not _gradient_flat_shape(mob)):
            if (mob.submobjects
                    and not isinstance(mob, (Arrow, DashedLine, Text))
                    and not getattr(mob, '_is_text', False)
                    and (split_mixed_z(mob)
                         or split_mixed_depth(mob, collect.viewport))):
                # CE flattens the family and stable-sorts every member by its
                # OWN z_index, so a subtree that disagrees (a DiGraph edge:
                # Line z=-1 with a z=0 arrow tip) cannot be one unit -- one z
                # slot would paint the tip with the edge instead of in the z=0
                # block, where a vertex it overlaps covers it.  The same holds
                # for depth under a ThreeDCamera: it sorts every member by its
                # own camera-space depth, so a container whose centre key is
                # nowhere near its children's keys (ThreeDAxes' NumberLine:
                # centre 0.0, cells -2.60..+2.48) cannot be one block either --
                # one key pins the whole axis to 0.0, on top of the sphere and
                # under the torus, both backwards from CE.  Queue the parent's
                # own paint at the unit key (children suppressed) and walk each
                # child so it reaches the queue at its own z and depth.  Arrow
                # / DashedLine / Text draw their children inside a single
                # specialised sender, so splitting them would double-draw the
                # tip or drop glyphs; they stay one unit regardless.
                collect.add(
                    depth_key(mob, collect.viewport),
                    lambda: self._send(mob, angle, parent_alpha=parent_alpha,
                                       parent_offset=parent_offset,
                                       parent_transforming=parent_transforming,
                                       parent_is_text=parent_is_text,
                                       _skip_children=True),
                    mob,
                )
                for sub in mob.submobjects:
                    # The parent paints itself at its own z and the children
                    # are queued separately, so the grow state has to travel
                    # with them -- the loan is only dropped once the queue has
                    # flushed (see release_grow).
                    need_gs, need_gp = lend_grow(mob, sub)
                    self._send(sub, angle, parent_alpha=parent_alpha,
                               parent_offset=parent_offset,
                               parent_transforming=parent_transforming,
                               parent_is_text=parent_is_text)
                    release_grow(collect, sub, need_gs, need_gp)
                return
            _k = depth_key(mob, collect.viewport)
            collect.add(
                _k,
                lambda: self._send(mob, angle, parent_alpha=parent_alpha,
                                   parent_offset=parent_offset,
                                   parent_transforming=parent_transforming,
                                   parent_is_text=parent_is_text),
                mob,
                batch=_batch,
            )
            return

        rot = get_anim_rotation(mob) + angle
        grow_rot = getattr(mob, '_grow_rot', 0.0)
        rot += grow_rot

        is_text = isinstance(mob, Text) or getattr(mob, '_is_text', False) or parent_is_text

        # A Surface's shaded cells (a plain 16-point quad each): park the face
        # and let the next flush pack the whole run in one native crossing.
        # Only when painting directly (`collect is None`): a collection pass
        # has to enqueue each cell at its own depth, like every other leaf.
        if (collect is None and not is_text and not mob.submobjects
                and parent_offset is None and rot == 0.0
                and self._batch_face_ok(mob)):
            self._face_run_append(mob, a)
            return

        # Common 2D leaves: skip the long subclass chain and style probes
        # below.  Only when the frame is painting directly (no depth/z queue)
        # and nothing routes the mobject through a special branch.
        if (collect is None and not parent_transforming and not is_text
                and not mob.__dict__.get('_transforming', False)
                and not mob.submobjects
                and self._fast_leaf(mob, a, w, h, rot, parent_offset)):
            return

        if _gradient_flat_shape(mob):
            self._send_vmobject(mob, a, w, h,
                                None if is_text else parent_offset, rot,
                                is_text=is_text)
            return

        if isinstance(mob, Text) and hasattr(mob, 'submobjects') and mob.submobjects:
            # Tag all text characters so they're recognized as text even
            # when rendered through an intermediate Group (e.g. LaggedStartMap).
            # This prevents the _transforming stroke logic in _send_vmobject
            # from adding unwanted borders to text characters during animation.
            # The baseline verdict comes from _text_baseline_for, which settles
            # it on the first drawn frame -- see that method for the
            # MatchersAndBooleanOps "highlight me" teleport it exists to stop.
            dy = self._text_baseline_for(mob)
            for sub in mob.submobjects:
                sd = sub.__dict__
                sd['_is_text'] = True
                if dy != 0.0:
                    sd['_baseline_dy'] = dy
                elif '_baseline_dy' in sd:
                    del sd['_baseline_dy']
            if getattr(mob, '_letter_alphas', None) is not None:
                # `parent_offset` used to be dropped here while the
                # `_send_vmobject` branch below it honoured it, so a Text that
                # had been `Write`-animated and was later carried inside a
                # shifted VGroup / LaggedStartMap drew at the group's ORIGIN
                # (its glyphs were projected from unshifted manim coords).
                self._send_text_write(mob, mob._letter_alphas, w, h, a,
                                      parent_offset)
            else:
                # Fast path: one Python pass over the glyphs into the root's
                # pending glyph run (no per-glyph _send_vmobject / _leaf_state
                # / ctypes cast).  Anything non-plain returns False and falls
                # back to the per-glyph cached walk below.
                if getattr(self, '_send_text_glyphs_fast', None) is not None \
                        and self._send_text_glyphs_fast(
                            mob, a, w, h, parent_offset, dy):
                    return
                # One cached send per glyph: `_send_vmobject`'s own
                # no-points branch does exactly this walk.
                pg_gs = getattr(mob, '_grow_scale', None)
                pg_gp = getattr(mob, '_grow_point', None)
                for sub in mob.submobjects:
                    # A detached fade wrapper (TransformMatchingShapes'
                    # mismatched source parts) parks its animated opacity on
                    # the glyph leaves, not on the Text root.  The old direct
                    # send passed the root alpha to every glyph, so those parts
                    # stayed fully opaque until clean_up popped them off --
                    # the target text overlaid the untouched source for the
                    # whole crossfade.
                    sub_a = a * float(get_anim_opacity(sub))
                    if sub_a <= 0.0:
                        continue
                    need_gs = pg_gs is not None and not hasattr(sub, '_grow_scale')
                    need_gp = pg_gp is not None and not hasattr(sub, '_grow_point')
                    if need_gs:
                        sub._grow_scale = pg_gs
                    if need_gp:
                        sub._grow_point = pg_gp
                    self._cached_vmobject_leaf(
                        sub, sub_a, w, h, 0.0, parent_offset, is_text=True)
                    if need_gs:
                        del sub._grow_scale
                    if need_gp:
                        del sub._grow_point
            return

        # MathTexPart is a VMobject (not VGroup) but holds Text submobjects
        # added by _build_math_part; its children carry the actual glyph data.
        elif isinstance(mob, (VGroup, Group, MathTexPart)):
            effective_alpha = parent_alpha * own_alpha
            if effective_alpha <= 0:
                return
            # DELETED: a block that tried to push the VGroup's stroke_width
            # down onto descendants that carry a stroke colour but no
            # stroke_width of their own ("e.g. AnimatedBoundary's text chars").
            # It has never once executed: the guard read
            #
            #     sc = desc.get_stroke_color()
            #     if sc is not None and sc != '#000000' ...
            #
            # and ManimColor.__eq__ RAISES TypeError against a str (verified:
            # "Cannot compare ManimColor with str"), so the exception was
            # swallowed by the surrounding `except Exception: pass` and
            # `desc.stroke_width` was never written.  It could not be switched
            # on by fixing the comparison either: it mutated the descendant
            # IN PLACE with no restore path, and `stroke_propagated` -- the set
            # that was supposed to remember what to put back -- was written and
            # never read.  Turning it on would leave every descendant of a
            # stroked VGroup permanently wider after the VGroup is gone (the
            # same stale-state trap as the old _grow_scale leak).  Removing it
            # restores the measured baseline: no propagation, no leak.
            vgroup_progress = getattr(mob, '_vulkan_progress', 1.0)
            subs = container_subs(mob)
            num_subs = len(subs)
            about = getattr(mob, '_rotation_about_point', None)
            is_3d = getattr(mob, '_rotation_3d', False)
            if (collect is None and not is_3d and not is_text
                    and rot == 0.0 and parent_offset is None
                    and about is None
                    and not getattr(mob, '_transforming', False)
                    and mob.__dict__.get('_grow_scale', 1.0) == 1.0
                    and mob.__dict__.get('_grow_point') is None
                    and len(subs) >= 4):
                try:
                    if all(self._batch_dash_ok(s) for s in subs):
                        self._send_dash_batch(subs, a)
                        return
                except Exception:
                    pass
            if (collect is None and not is_3d and not is_text
                    and rot == 0.0 and parent_offset is None
                    and about is None
                    and not getattr(mob, '_transforming', False)
                    and mob.__dict__.get('_grow_scale', 1.0) == 1.0
                    and mob.__dict__.get('_grow_point') is None
                    and len(subs) >= 4):
                try:
                    if all(self._batch_quad_ok(s) for s in subs):
                        self._send_quad_batch(subs, a)
                        return
                except Exception:
                    pass
            # A container with no geometry of its own (a Surface, most VGroups)
            # has nothing to shift: its own-points centre equals the family
            # centre, so its children inherit exactly `parent_offset`.  Skip
            # the family-wide bounds walk; on a 10k-face Surface the old
            # `get_center()` here cost ~100 ms/frame.
            own_pts = mob.points
            if len(own_pts) == 0:
                offset = parent_offset
            else:
                try:
                    # `path_center` is `get_center()`'s bounds centre built
                    # from the family's anchors without Mobject's
                    # critical-point machinery.
                    vgroup_center = np.array(path_center(mob), dtype=float)
                    original_center = np.array(own_pts.mean(axis=0), dtype=float)
                    offset = vgroup_center - original_center
                    if parent_offset is not None:
                        offset = offset + parent_offset
                except Exception:
                    offset = parent_offset
            if is_3d:
                for _i, sub in self._paint_order(mob.family_members_with_points()):
                    if hasattr(sub, 'points') and len(sub.points) > 0:
                        need_gs, need_gp = lend_grow(mob, sub)
                        if getattr(self, '_paint_queue', None) is not None:
                            # Collection pass: this cell has to reach the
                            # queue like every other leaf, or a mobject being
                            # rotated in 3D would paint ahead of its depth.
                            _q = self._paint_queue
                            if (offset is None and not is_text
                                    and self._batch_face_ok(sub)):
                                # A shaded cell goes straight into the face
                                # run at flush time: its own `_send` walk can
                                # only land in `_send_vmobject`, which the run
                                # reproduces (see `_batch_face_ok`).
                                _fa = effective_alpha * get_anim_opacity(sub)
                                if _fa > 0.0:
                                    _q.add(depth_key(sub, _q.viewport),
                                           None, sub, batch=('face', _fa))
                                    release_grow(_q, sub, need_gs, need_gp)
                                    continue
                            self._send(sub, 0.0, parent_alpha=effective_alpha,
                                       parent_offset=offset,
                                       parent_transforming=getattr(mob, '_transforming', False) or parent_transforming,
                                       parent_is_text=is_text)
                        else:
                            self._send_vmobject(sub, effective_alpha, w, h, offset, 0.0, is_text=is_text)
                        release_grow(getattr(self, '_paint_queue', None), sub,
                                     need_gs, need_gp)
                return
            # A container may carry geometry of its OWN.  ``Axes.plot_line_graph``
            # builds its polyline with ``VGroup.set_points_as_corners`` and adds no
            # children at all, so ``subs`` is empty and the walk below painted
            # NOTHING: HeatDiagramPlot lost its yellow line while its vertex dots
            # (a child VGroup) drew fine.  CE keeps every family member that has
            # points -- ``extract_mobject_family_members(...,
            # only_those_with_points=True)`` runs over ``get_family()``, which
            # starts with the container itself -- so paint the container's own path
            # here, in that same pre-order slot, and only then walk the children.
            #
            # It must not take ``offset``: that is the family bbox centre minus the
            # MEAN of the own points, a shape statistic rather than a coordinate
            # difference, and it measures (-0.525, +0.75) units on HeatDiagramPlot's
            # line -- 71 px left and 101 px up from CE at 1080p.  Same rule as
            # ``test_dot_with_label``: a member's geometry comes from its OWN
            # points.  Children keep the offset they were given; only a pivot
            # rotation (``_rotation_about_point``) displaces this path, exactly as
            # it displaces every child below.
            if isinstance(mob, VMobject) and mob.has_points():
                own_offset = parent_offset
                if about is not None and rot != 0.0:
                    own_center = np.array(mob.get_center(), dtype=float)
                    rel = own_center - np.array(about, dtype=float)
                    _cos, _sin = math.cos(rot), math.sin(rot)
                    _pivot = np.array(about, dtype=float)
                    new_center = _pivot + np.array([rel[0] * _cos - rel[1] * _sin,
                                                    rel[0] * _sin + rel[1] * _cos,
                                                    0.0])
                    _delta = new_center - own_center
                    own_offset = (_delta if parent_offset is None
                                  else _delta + parent_offset)
                if collect is not None:
                    # Collection pass: the own path has to reach the queue like
                    # every other leaf, or it would paint out of frame order.
                    collect.add(
                        depth_key(mob, collect.viewport),
                        lambda: self._send_vmobject(mob, effective_alpha, w, h,
                                                    own_offset, rot,
                                                    is_text=is_text),
                        mob,
                    )
                else:
                    self._send_vmobject(mob, effective_alpha, w, h, own_offset,
                                        rot, is_text=is_text)
            # One vectorised depth pass for a container of shaded cells: the
            # per-face bbox-centre projection (`depth_key`) cost ~57 ms/frame
            # on a 9,800-cell Surface.
            _face_keys = None
            if collect is not None and len(subs) >= 8:
                _face_keys = self._face_depth_key_map(subs, collect.viewport)
            for i, sub in self._paint_order(subs):
                sub_offset = offset
                if about is not None and rot != 0.0:
                    sub_center = np.array(sub.get_center(), dtype=float)
                    rel = sub_center - np.array(about, dtype=float)
                    cos_a = math.cos(rot)
                    sin_a = math.sin(rot)
                    rx = rel[0] * cos_a - rel[1] * sin_a
                    ry = rel[0] * sin_a + rel[1] * cos_a
                    new_center = np.array(about, dtype=float) + np.array([rx, ry, 0.0])
                    sub_offset = sub_offset + (new_center - sub_center)
                if (vgroup_progress < 1.0 and num_subs > 1
                        and not getattr(mob, '_vulkan_points_partial', False)):
                    # CE's ``Animation.get_sub_alpha``:
                    #   full_length = (num - 1) * lag_ratio + 1
                    #   value       = alpha * full_length
                    #   lower       = index * lag_ratio
                    # ``Create``/``Uncreate`` stamp their own ``lag_ratio`` on
                    # the mobject; anything else keeps the historical
                    # lag_ratio == 1.0 split.
                    lag = float(getattr(mob, '_vulkan_lag_ratio', 1.0) or 0.0)
                    full_length = (num_subs - 1) * lag + 1
                    value = vgroup_progress * full_length
                    lower = i * lag
                    sub_progress = max(0.0, min(1.0, value - lower))
                    sub._vulkan_progress = sub_progress
                    # What *we* put there, so release_split() can take it back
                    # once the container's own animation finishes.
                    sub._vsplit_progress = sub_progress
                sub_rot = rot
                sub_is_text = isinstance(sub, Text) or getattr(sub, '_is_text', False)
                effective_sub_offset = None if sub_is_text else sub_offset
                # Propagate _grow_scale/_grow_point from parent VGroup to submobjects
                # so animations like Indicate that set these on the VGroup correctly
                # scale individual characters/text pieces.
                need_gs, need_gp = lend_grow(mob, sub)
                # A shaded 16-point cell (a Surface's face) goes straight into
                # the frame's face run at flush time: its own `_send` walk can
                # only land in `_send_vmobject`, whose output the run
                # reproduces bit for bit (see `_batch_face_ok`).  The depth key
                # and family slot are the same ones `_send` would queue.
                _skip_ids = getattr(self, '_skip_family_ids', None)
                if (collect is not None and effective_sub_offset is None
                        and sub_rot == 0.0 and not sub_is_text
                        and self._batch_face_ok(sub)
                        and not (_skip_ids and id(sub) in _skip_ids)):
                    _face_alpha = effective_alpha * get_anim_opacity(sub)
                    if _face_alpha > 0.0:
                        if _face_keys is not None and id(sub) in _face_keys:
                            _key = _face_keys[id(sub)]
                        else:
                            _key = depth_key(sub, collect.viewport)
                        collect.add(_key, None, sub,
                                    batch=('face', _face_alpha))
                        release_grow(collect, sub, need_gs, need_gp)
                        continue
                _b = None
                if (collect is not None and effective_sub_offset is None
                        and sub_rot == 0.0 and not sub_is_text
                        and not getattr(mob, '_transforming', False)):
                    if self._batch_poly_ok(sub):
                        _b = ('poly', float(effective_alpha))
                    elif self._batch_quad_ok(sub):
                        _b = ('quad', float(effective_alpha))
                self._send(sub, sub_rot, parent_alpha=effective_alpha, parent_offset=effective_sub_offset, parent_transforming=getattr(mob, '_transforming', False) or parent_transforming, parent_is_text=is_text, _batch=_b)
                release_grow(getattr(self, '_paint_queue', None), sub,
                             need_gs, need_gp)
            return

        # A non-VGroup, non-text container with no points of its own (a
        # ``Graph``, a ``MathTex``) reaches here only while the collection
        # pass is open: it paints none of its own pixels, it merely
        # dispatches to its children (see ``_paint_as_unit``).  Take each
        # child onto the queue individually so every leaf is sorted against
        # the whole frame -- painting the subtree at this node's key grouped
        # all of a polyhedron's cells and edges at the graph's centre, which
        # inverted over 35 members against CE.
        if collect is not None:
            for _i, sub in self._paint_order(container_subs(mob)):
                # This container paints no pixels of its own, but a grow
                # animation still targets it: its children are queued here
                # one by one and must inherit the state (the loan is dropped
                # when the queue flushes).
                need_gs, need_gp = lend_grow(mob, sub)
                _b = None
                if (parent_offset is None and rot == 0.0
                        and not parent_transforming):
                    if self._batch_poly_ok(sub):
                        _b = ('poly', float(a))
                    elif self._batch_quad_ok(sub):
                        _b = ('quad', float(a))
                self._send(sub, rot, parent_alpha=a, parent_offset=parent_offset,
                           parent_transforming=parent_transforming,
                           parent_is_text=is_text, _batch=_b)
                release_grow(collect, sub, need_gs, need_gp)
            return

        # During generic VMobject transforms we default to bezier path rendering.
        # However, axis-aligned quads (Square/Rectangle) render more robustly
        # via the polygon path — unless they're morphing into a curved shape
        # (e.g. square→circle) which produces many vertices and needs bezier
        # smoothing.  Use vertex count to distinguish: 4-vert quad = rotating
        # (test 72, polygon path); >4 verts = morphing (test 3, bezier path).
        if getattr(mob, '_transforming', False) or parent_transforming:
            try:
                vert_count = len(mob.get_vertices()) if hasattr(mob, 'get_vertices') else 0
            except AttributeError:
                vert_count = 0
            # A transforming Square/Rectangle with <=4 anchors is only a true
            # quad — safe to render through the straight-edged _send_polygon —
            # when its edges are genuinely straight (an affine/rotational warp
            # keeps each edge's two bezier control points collinear with the
            # chord between its anchors).  A non-affine point warp such as
            # Homotopy (y += A*sin(x)) bends the control points off the chord,
            # so the top/bottom edges become curves and must be rendered as a
            # bezier path (_send_vmobject).  Collapsing them to the 4 straight
            # corner-to-corner chords makes the square a rigid parallelogram —
            # the "moving top/bottom edges should be flexible" complaint.
            quad_edges_straight = True
            if isinstance(mob, (Square, Rectangle)):
                try:
                    quad_edges_straight = self._edges_are_straight(mob.points)
                except Exception:
                    quad_edges_straight = True
            is_quad_morph = (isinstance(mob, (Square, Rectangle)) and vert_count <= 4
                             and not getattr(mob, '_apply_method', False)
                             and quad_edges_straight)
            if not is_quad_morph:
                # FocusOn: route through _send_dot so the dot renders
                # as a proper circle instead of bezier path
                if getattr(mob, '_focus_on_dot', False):
                    self._send_dot(mob, a, w, h)
                    return
                # Arrow: during Rotating/transforms, _send_vmobject only
                # renders the shaft bezier -- the tip polygon is a submobject
                # that never gets drawn.  Route a straight shaft through
                # _send_arrow (shaft + mob.tip); a wave/Homotopy bends the
                # shaft, so draw the points and then walk the family or the
                # head disappears for the whole wave (issue #93).
                if isinstance(mob, Arrow):
                    screen_rot = -rot
                    straight = self._path_is_a_straight_cubic(mob)
                    if straight:
                        self._dbg_arrow(mob, "transforming",
                                        parent_transforming)
                        self._send_arrow(mob, a, w, h, screen_rot,
                                         None if is_text else parent_offset)
                    else:
                        self._send_vmobject(mob, a, w, h,
                                            None if is_text else parent_offset,
                                            0.0, is_text=is_text)
                    self._send_arrow_children(
                        mob, a, rot, parent_offset, is_text,
                        parent_transforming, skip_tip=straight)
                    return
                self._send_vmobject(mob, a, w, h, None if is_text else parent_offset, 0.0, is_text=is_text)
                return

        screen_rot = -rot

        # Images have no rgba arrays and four corner points, so the shape
        # senders below cannot express them (they used to fall through to
        # _send_vmobject as an opaque white quad).  Plan 4.4B routes them to the
        # native texture pipeline instead.
        if isinstance(mob, AbstractImageMobject) and not is_text:
            from real_time_manim.render.image import send_image
            if send_image(self, mob, a):
                # CE paints the image's FAMILY, not just the bitmap:
                # `ImageMobjectFromCamera.add_display_frame` (and the ctor's
                # `default_display_frame_config`) put a `SurroundingRectangle`
                # in `submobjects`, and the camera strokes it over the bitmap.
                # Returning here skipped it, so the wiki's
                # `04-图形与文本/15-图片与SVG-imagefromcamera` clip showed the
                # captured image with NO border while CE draws a TEAL frame --
                # end-state ink 24 % short, the largest end-state ink gap in
                # the whole wiki sweep.  Paint the children AFTER the bitmap,
                # which is the order CE's camera uses.
                for sub in getattr(mob, "submobjects", None) or ():
                    self._send(sub, angle, parent_alpha=parent_alpha,
                               parent_offset=parent_offset,
                               parent_transforming=parent_transforming,
                               parent_is_text=parent_is_text)
                return

        # For squares/rectangles whose points are already rotated (e.g. by
        # .animate.rotate()), the native rect dispatcher computes from the
        # axis-aligned width/height and would lose the true corner geometry.
        # Route those through the polygon path rather than _send_vmobject so
        # the fill stays a full convex quad instead of going through Bezier
        # tessellation.
        # A RoundedRectangle -- `SurroundingRectangle(corner_radius=...)` is one
        # -- IS a Rectangle subclass, but `get_vertices()` returns the arc
        # *anchors*, not the curved path, so drawing chords between them chamfers
        # every corner (measured: a bright 45-degree cut across the corner where
        # CE's arc leaves the frame background).  Take the polygon path only when
        # the edges really are straight; a rounded one falls through to the point
        # path, which tessellates the arcs.
        _quad_flat = True
        if isinstance(mob, (Square, Rectangle)) and not is_text:
            try:
                _quad_flat = self._edges_are_straight(mob.points)
            except Exception:
                _quad_flat = True
            if _quad_flat:
                # An OPEN quad reached here without a tracked-reveal tag must
                # not use the quad senders: `_send_polygon` closes the vertex
                # ring and `_send_square` rebuilds a full quad from
                # `side_length`, so both draw a spurious chord back to the
                # start (see `_ring_is_untracked_open`).  Tracked cuts keep
                # the polygon path, which rebuilds the cut prefix open.
                if self._ring_is_untracked_open(mob):
                    _quad_flat = False
        if isinstance(mob, (Square, Rectangle)) and not is_text and _quad_flat:
            drawn = False
            try:
                # Always route axis-aligned quads through the polygon path.
                # This keeps fills solid both for .animate.rotate() (points already
                # rotated) and for Rotating/Rotate (rotation supplied in screen_rot).
                self._send_polygon(
                    mob,
                    mob.get_vertices(),
                    a,
                    rot_override=screen_rot,
                    parent_offset=parent_offset,
                )
                drawn = True
            except Exception:
                drawn = False
            if drawn:
                # A Rectangle may carry submobjects -- manim's SampleSpace turns
                # its divided parts into children -- and manim's family walk
                # paints parent first, then children on top.  Returning here
                # without walking them dropped the divisions entirely (the
                # SampleSpace showed only its base fill; charts d(last) -6.33).
                # A split mixed-z parent (split_mixed_z) painted only itself
                # and had its children queued separately at their own z.
                if not _skip_children:
                    for _i, sub in depth_order(getattr(mob, 'submobjects', ()) or ()):
                        # The quad sender just drew the BORDER with this
                        # mobject's `_grow_scale`; the children (a Rectangle's
                        # `grid_lines`, a SampleSpace's dividers) are drawn by
                        # their own senders, which read the channels off
                        # themselves -- without the loan a channel-only grow
                        # (an RTM animation, Flash, Circumscribe) leaves the
                        # contents at full size inside a scaled border.
                        # manim's own grows need no loan: they scale the points
                        # instead of writing a channel (see `_write_grow`).
                        need_gs, need_gp = lend_grow(mob, sub)
                        self._send(sub, rot, parent_alpha=a, parent_offset=parent_offset,
                                   parent_transforming=parent_transforming,
                                   parent_is_text=is_text)
                        release_grow(getattr(self, '_paint_queue', None), sub,
                                     need_gs, need_gp)
                return

        if isinstance(mob, Square):
            if not _quad_flat:
                # _quad_flat is False when the points are genuinely curved, and
                # the comment above promises those "fall through to the point
                # path, which tessellates the arcs".  They did not: the dispatch
                # below is class-based, so _send_square rebuilt an axis-aligned
                # quad from side_length.  A Square that became a circle
                # (MobjectPositioningAndStyling's ghost) has class Square but
                # 32 bezier points -- it was drawn as the wrong shape and the
                # scene's A collapsed 0.859 -> 0.001.  Send them to the generic
                # renderer instead, which is what the comment promised.
                self._send_vmobject(mob, a, w, h,
                                    None if is_text else parent_offset, rot,
                                    is_text=is_text)
            else:
                self._send_square(mob, a, w, h, screen_rot, parent_offset)
        elif isinstance(mob, Rectangle):
            if not _quad_flat:
                # same: a RoundedRectangle must reach the bezier tessellator,
                # not _send_rectangle's axis-aligned width/height quad.
                self._send_vmobject(mob, a, w, h,
                                    None if is_text else parent_offset, rot,
                                    is_text=is_text)
            else:
                self._send_rectangle(mob, a, w, h, screen_rot, parent_offset)
        elif isinstance(mob, Ellipse):
            # `_send_ellipse` rebuilds rx/ry from `mob.width/height`, i.e. from
            # the bounding box of the points that exist, and then windows that
            # by `_vulkan_progress`.  On a path manim's ShowPartial has already
            # cut, that box is the DRAWN PART's -- half way through a Create the
            # true ry is used at half value -- and the window cuts the result a
            # second time.  Measured on CutEllipse: CE a full-height dome, RTM a
            # flat one, mean|d| 2.38 against a 0.75 baseline.  Same rule as the
            # Circle branch below: a shape that is being drawn comes off the
            # point path, which renders the points that are actually there.
            _e_progress = getattr(mob, '_vulkan_progress', 1.0)
            # Same window rule as the Circle branch: a ShowPassingFlash carries
            # lower/upper, and `_send_ellipse` reads only `_vulkan_progress`, so
            # once `upper` clamps to 1.0 the window is dropped and the whole
            # ellipse is drawn (RTM's own flash, which never writes
            # `_vulkan_progress`, bails at `progress <= 0` and draws nothing at
            # all).  An explicit window takes the point path, which honours it.
            _e_window = hasattr(mob, "_vulkan_progress_upper")
            _e_cut_open = False
            if mob.__dict__.get('_vulkan_points_partial', False):
                try:
                    _ep0 = mob.points[0]; _ep1 = mob.points[-1]
                    _e_cut_open = not (abs(_ep0[0] - _ep1[0]) < 1e-4
                                       and abs(_ep0[1] - _ep1[1]) < 1e-4)
                except Exception:
                    _e_cut_open = False
            if _e_window or 0.0 < _e_progress < 1.0 or _e_cut_open:
                self._send_vmobject(mob, a, w, h,
                                    None if is_text else parent_offset, rot,
                                    is_text=is_text)
            else:
                self._send_ellipse(mob, a, w, h, screen_rot, parent_offset)
        elif isinstance(mob, Dot):
            # A partial draw (Create/Write/ShowPassingFlash) has to reveal the
            # DISC, not pop it in: `_send_dot` submits `stroke_progress = 1.0`
            # and native's fill ignores that channel anyway, so `Create(Dot)`
            # planted a full yellow disc on the animation's first frame.
            # Measured on the wiki 03-动画/变换/02b-更多函数驱动 (the yellow
            # `d`): RTM full at frame 80 of a 0.4 s Create where CE is 3 px at
            # 80, 52 at 84, 94 at 88.  The point path cuts both the stroke and
            # the fill array to the drawn prefix, which is exactly CE's
            # `pointwise_become_partial` on a fill-only shape.
            _d_progress = getattr(mob, '_vulkan_progress', 1.0)
            _d_sw = mob.__dict__.get('stroke_width', 0)
            try:
                _d_stroked = _d_sw is not None and float(
                    _d_sw if isinstance(_d_sw, (int, float)) else _d_sw.max()) > 1e-9
            except Exception:
                _d_stroked = False
            if (hasattr(mob, "_vulkan_progress_upper") or _d_progress < 1.0
                    or not self._dot_path_is_round(mob) or _d_stroked):
                self._send_vmobject(mob, a, w, h,
                                    None if is_text else parent_offset, rot,
                                    is_text=is_text)
            else:
                self._send_dot(mob, a, w, h, parent_offset)
        elif isinstance(mob, Circle):
            # same reasoning as the Arc branch: a partially drawn circle keeps the
            # real radius on the point path (native progress counts segments of a
            # full-radius circle, and on a cut arc `mob.get_center()` is the arc's
            # own bbox centre, not the circle's, so `|get_start() - get_center()|`
            # is not the radius -- `_send_circle` now derives the radius from the
            # on-curve start instead of `mob.width`, which also measured the
            # off-curve handles and inflated a rotating circle by 3.46 %).
            _c_progress = getattr(mob, '_vulkan_progress', 1.0)
            # A ShowPassingFlash publishes its sweep as a lower/upper WINDOW,
            # not as a single progress: `_write_passing_flash` sets
            # `_vulkan_progress = upper` too, so once `upper` clamps to 1.0 the
            # test `0.0 < progress < 1.0` goes FALSE and the shape falls to
            # `_send_circle`, which reads only `_vulkan_progress` (1.0) and
            # never `point_path_bounds` -- the last slice of the sweep drew the
            # WHOLE disc instead of [lower, 1.0].  Measured on
            # ShowPassingFlash(time_width=0.3): frames 43-60 went to
            # `_send_circle` with window (0.7, 1.0).  RTM's OWN
            # ShowPassingFlash is worse -- it never writes `_vulkan_progress`
            # at all (it stays at the 0.0 `begin()` set), so the test failed at
            # EVERY frame and `_send_circle` bailed at `progress <= 0`: a flash
            # over a Circle emitted zero shape calls for the whole animation
            # while Line and Square, whose senders read `point_path_bounds`,
            # drew fine.  An explicit window therefore takes the point path,
            # which honours lower and upper.
            _c_window = hasattr(mob, "_vulkan_progress_upper")
            # A Circle whose anchors no longer sit on ONE circle (stretched /
            # apply_matrix-ed / anisotropically generated points) is an ellipse
            # or some other bezier in a Circle's clothing: `_send_circle`'s
            # single radius would draw it as a disc.  `_circle_round_radius`
            # returns None for those and the point path draws the real curve.
            _c_round = self._circle_round_radius(mob) is not None
            # A Circle inside a 3D scene is not a circle on screen.  At phi=70 a
            # horizontal cap projects to a 60x21 px ELLIPSE, while `_send_circle`
            # draws a full-radius disc from `mob.width` -- measured on
            # SolidPrimitives3D: the Cylinder's two end caps bulged ~21 px past
            # the body at BOTH ends (957 + 883 px of excess fill).  When the
            # camera carries a rotation, hand the mobject to the point path,
            # which projects every point (and its z) individually.
            _vp3d = False
            try:
                from real_time_manim.camera_state import get_viewport
                _vp = get_viewport()
                _vp3d = _vp is not None and _vp.rotation is not None
            except Exception:
                _vp3d = False
            _c_cut_open = False
            if mob.__dict__.get('_vulkan_points_partial', False):
                try:
                    _p0 = mob.points[0]; _p1 = mob.points[-1]
                    _c_cut_open = not (abs(_p0[0] - _p1[0]) < 1e-4
                                       and abs(_p0[1] - _p1[1]) < 1e-4)
                except Exception:
                    _c_cut_open = False
            if (_vp3d or _c_window or not _c_round or 0.0 < _c_progress < 1.0
                    or _c_cut_open):
                self._send_vmobject(mob, a, w, h, None if is_text else parent_offset,
                                    rot, is_text=is_text)
            else:
                self._send_circle(mob, a, w, h, screen_rot, parent_offset)
        elif isinstance(mob, Arrow):
            # Same rule as Line: `_send_arrow` strokes the shaft between the
            # path's endpoints plus `mob.tip`, which is only the arrow's shape
            # while the shaft is still one straight cubic.  A bent shaft (wave,
            # Homotopy) takes the point path, and the tip is then a normal
            # submobject that this walk must draw (issue #93).
            straight = self._path_is_a_straight_cubic(mob)
            if straight:
                self._dbg_arrow(mob, "main", parent_transforming)
                self._send_arrow(mob, a, w, h, screen_rot, parent_offset)
            else:
                self._send_vmobject(mob, a, w, h, None if is_text else parent_offset,
                                    rot, is_text=is_text)
            # `_send_arrow` draws the shaft AND `mob.tip`, so the end tip is
            # skipped only in that case (otherwise it would be painted twice).
            # Everything else -- a LabeledArrow's `Label`, a DoubleArrow's
            # `start_tip` -- is always walked: report R10-2's label was once
            # never drawn at all (`label_probe.py`: AddLine x2 +
            # AddBezierPath x1 only).
            self._send_arrow_children(mob, a, rot, parent_offset, is_text,
                                      parent_transforming, skip_tip=straight)
        elif isinstance(mob, DashedLine):
            self._send_dashed_line(mob, a, w, h, screen_rot, parent_offset)
        elif isinstance(mob, Line):
            # `_send_line` strokes points[0] -> points[-1] only, so a Line that
            # became a closed curve (or a Line(path_arc=...)) must tessellate.
            if self._path_is_a_straight_cubic(mob):
                self._send_line(mob, a, w, h, screen_rot, parent_offset)
            else:
                self._send_vmobject(mob, a, w, h, None if is_text else parent_offset,
                                    rot, is_text=is_text)
        elif isinstance(mob, Arc):
            # `_send_arc` reads mob.radius / start_angle -- construction-time
            # attributes that a partial draw (`Create`) or a scale does not
            # update, so an arc that is being drawn or morphed has to go through
            # the point path, which tessellates the actual points and honours
            # `_vulkan_progress` (plan 4.2).
            #
            # A fill-bearing arc has to take that road too: `_send_arc` has only
            # a stroke branch -- it never reads `fill_rgbas` -- and
            # `_stroke_width` turns manim's `stroke_width=0` into 0.0 px, so a
            # fill-only arc submitted NOTHING at all and the element never
            # appeared (report #8: ArcsAndCurves' Sector CE 2626 px vs RTM 0,
            # AnnularSector CE 2124 px vs RTM 0; the missing area equals the
            # shoelace of the points we dropped).  manim builds both with
            # fill_opacity=1 and stroke_width=0, which is the normal way to
            # make a filled wedge.
            _arc_progress = getattr(mob, '_vulkan_progress', 1.0)
            # Same window rule as Circle/Ellipse: a ShowPassingFlash carries
            # lower/upper, but `_send_arc` reads only `_vulkan_progress`, so
            # once `upper` clamps to 1.0 the window is dropped and the WHOLE
            # arc is drawn; RTM's own flash never writes `_vulkan_progress` at
            # all, so `_send_arc` bailed at `progress <= 0` and a flash over a
            # stroke-only Arc emitted zero shape calls for the whole animation.
            _arc_window = hasattr(mob, "_vulkan_progress_upper")
            try:
                _arc_fill = alpha_max(mob.fill_rgbas)
            except Exception:
                _arc_fill = 0.0
            if (_arc_window or 0.0 < _arc_progress < 1.0 or _arc_fill > 0.0
                    or getattr(mob, '_transforming', False)):
                self._send_vmobject(mob, a, w, h, None if is_text else parent_offset,
                                    rot, is_text=is_text)
            else:
                # `screen_rot`/`parent_offset`: `_send_arc` has always taken
                # both (it projects each control point itself) but the dispatch
                # never passed them, so a rotating or grouped Arc rendered
                # unrotated and untranslated.
                self._send_arc(mob, a, w, h, screen_rot, parent_offset)
        elif isinstance(mob, (Polygon, Polygram)):
            # native AddPolygon *silently drops* any polygon with more than
            # MAX_POLYGON_VERTS (64) vertices (platform.c: `vert_count <=
            # MAX_POLYGON_VERTS`), and its fill loop also indexes edge_lens[64].
            # Axes.get_area() returns an 84-vertex Polygon, so the whole filled
            # area disappeared (GraphAreaPlot lit 8782 vs CE 27905).  Route the
            # big ones through the bezier path, which tessellates and fills up
            # to 1024 segments.
            #
            # A GRADIENT fill has to take that road too, whatever its size:
            # AddPolygon carries one `r,g,b` and no axis (native/platform.h),
            # so a ramp CE paints as a cairo.LinearGradient arrived as one flat
            # colour.  Measured on the synthetic 5-vertex
            # `RegularPolygon(5).set_color((RED, BLUE))` of
            # tools/_probe_gradient_poly.py: RTM (250,99,84) across the whole
            # shape while CE ramps (133,167,181) -> (208,123,120) along it --
            # mean|diff| 5.74 with 80/90 frames over the 4.0 threshold.  The
            # bezier path hands native the two stops plus the projected
            # `get_gradient_start_and_end_points()` axis (render/util.py
            # `shaded_fill_gradient`), which is exactly what the >64-vertex
            # branch below has always done; small polygons keep AddPolygon.
            _verts = mob.get_vertices()
            _too_many = (_verts is not None
                         and len(_verts) > NATIVE_MAX_POLYGON_VERTS)
            # `round_corners()` keeps the Polygon class but replaces every
            # corner with a bezier arc; `get_vertices()` then returns the arc
            # *anchors*, so chording them chamfers the corners.  Measured on
            # wiki 04-图形与文本/03-多边形与星形-stars_round: both trapezoids
            # (round_corners(0.15) / (0.55)) were drawn with sharp corners
            # while CE rounds them.  Same guard the Square/Rectangle branch
            # above already uses: straight edges only.
            _flat_poly = True
            try:
                _flat_poly = (self._edges_are_straight(mob.points)
                              and not self._ring_is_untracked_open(mob))
            except Exception:
                _flat_poly = True
            if _too_many or fill_gradient_stops(mob) is not None or not _flat_poly:
                self._send_vmobject(mob, a, w, h, None if is_text else parent_offset,
                                    rot, is_text=is_text)
            else:
                # `parent_offset` / `screen_rot` belong here too: `_send_polygon`
                # reads them off its arguments and the dispatch used to drop
                # both, so a Polygon inside a translated/rotated group was drawn
                # at the group's origin, unrotated.
                self._send_polygon(mob, _verts, a, rot_override=screen_rot,
                                   parent_offset=parent_offset)
        elif isinstance(mob, PMobject):
            # 点云/PMobject：逐点画，别走贝塞尔填充（实测会糊成实心，ink 差 4 倍）
            # `screen_rot`, not `rot`: `_send_point_cloud` rotates in SCREEN
            # space about the projected centre, exactly like `_send_line` /
            # `_send_arc`, so handing it the manim-space angle spun every
            # rotating point cloud the wrong way.
            self._send_point_cloud(mob, a, w, h, rot=screen_rot, parent_offset=parent_offset)
        elif isinstance(mob, Point):
            self._send_point(mob, a, w, h, parent_offset)
        else:
            try:
                # `points` directly: `get_points` is the compatibility getter
                # and this is the leaf path for every plain VMobject.
                pts = mob.points
                if len(pts) >= 2:
                    self._send_vmobject(mob, a, w, h, parent_offset, rot, is_text=is_text)
            except Exception:
                pass

        # Some non-VGroup types (e.g. NumberLine) hold submobjects
        # (tick marks, etc.) that must be rendered separately. Arrow is
        # already fully handled by _send_arrow.  A split mixed-z parent (see
        # split_mixed_z) arrives with _skip_children: its children were queued
        # separately at their own z, so it must paint only itself here.
        if (not _skip_children
                and not isinstance(mob, (Text, VGroup, Group, MathTexPart, Arrow, DashedLine))
                and hasattr(mob, 'submobjects') and mob.submobjects):
            if (collect is None and rot == 0.0 and parent_offset is None
                    and not is_text
                    and not getattr(mob, '_transforming', False)
                    and len(mob.submobjects) >= 4):
                try:
                    if all(self._batch_dash_ok(s) for s in mob.submobjects):
                        self._send_dash_batch(mob.submobjects, a)
                        return
                except Exception:
                    pass
            if (collect is None and rot == 0.0 and parent_offset is None
                    and not is_text
                    and not getattr(mob, '_transforming', False)
                    and len(mob.submobjects) >= 4):
                try:
                    if all(self._batch_quad_ok(s) for s in mob.submobjects):
                        self._send_quad_batch(mob.submobjects, a)
                        return
                except Exception:
                    pass
            for _i, sub in depth_order(mob.submobjects):
                # The sender above drew `mob` with its `_grow_scale`; the
                # children are drawn by their own senders, so hand the state
                # down (and take it back once painted) or a grow leaves the
                # contents unscaled inside a scaled parent.
                need_gs, need_gp = lend_grow(mob, sub)
                self._send(sub, rot, parent_alpha=a, parent_offset=parent_offset,
                           parent_transforming=parent_transforming, parent_is_text=is_text)
                release_grow(getattr(self, '_paint_queue', None), sub,
                             need_gs, need_gp)

