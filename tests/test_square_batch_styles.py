# -*- coding: utf-8 -*-
"""Parity of the vectorised square style gatherer and viewport cache."""
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from manim import BLUE, YELLOW, Square  # noqa: E402
from real_time_manim.animations import (  # noqa: E402
    get_anim_opacity,
    set_anim_opacity,
)
from real_time_manim.render.shapes.stroke import StrokeMixin  # noqa: E402
from real_time_manim.render.util import (  # noqa: E402
    alpha_max,
    get_fill_rgb_raw,
    get_stroke_rgb,
)
from real_time_manim.window import paint as paint_mod  # noqa: E402
from real_time_manim.window.paint import (  # noqa: E402
    PaintMixin,
    _square_batch_styles,
)


class _Win(StrokeMixin):
    win_h = 1080


def _squares():
    mobs = []
    for i in range(5):
        s = Square(side_length=0.45)
        s.set_fill(BLUE if i % 2 else YELLOW, 0.35 + 0.1 * i)
        s.set_stroke("#FF0000" if i == 2 else YELLOW,
                     width=1 + i, opacity=0.6)
        s.move_to([-4 + i * 0.8, 0, 0])
        mobs.append(s)
    return mobs


def test_fast_square_styles_match_scalar_helpers():
    win = _Win()
    mobs = _squares()
    set_anim_opacity(mobs[1], 0.4)
    try:
        a = 0.75
        ratio = win.win_h / win._unit_frame_height()
        got = _square_batch_styles(mobs, a, ratio)
        assert got is not None
        fill, stroke, fo, so, anim, px = got

        exp_fill = np.array([get_fill_rgb_raw(m) for m in mobs],
                            dtype=np.int64)
        exp_stroke = np.array([get_stroke_rgb(m) for m in mobs],
                              dtype=np.int64)
        exp_fo = np.array([alpha_max(m.fill_rgbas)
                           if len(m.fill_rgbas) else 0.0 for m in mobs])
        exp_so = np.array([alpha_max(m.stroke_rgbas)
                           if len(m.stroke_rgbas) else 0.0 for m in mobs])
        exp_anim = np.array([get_anim_opacity(m) for m in mobs]) * a
        exp_px = np.array([win._stroke_width(m) for m in mobs])

        assert np.array_equal(fill, exp_fill)
        assert np.array_equal(stroke, exp_stroke)
        assert np.array_equal(fo, exp_fo)
        assert np.array_equal(so, exp_so)
        assert np.array_equal(anim, exp_anim)
        assert np.array_equal(px, exp_px)
    finally:
        for m in mobs:
            set_anim_opacity(m, 1.0)


def test_unusual_square_style_arrays_fall_back():
    mobs = _squares()
    assert _square_batch_styles(mobs, 1.0, 135.0) is not None

    multi_fill = _squares()
    multi_fill[0].fill_rgbas = np.vstack([multi_fill[0].fill_rgbas,
                                          multi_fill[0].fill_rgbas])
    assert _square_batch_styles(multi_fill, 1.0, 135.0) is None

    empty_fill = _squares()
    empty_fill[0].fill_rgbas = np.empty((0, 4))
    assert _square_batch_styles(empty_fill, 1.0, 135.0) is None

    multi_stroke = _squares()
    multi_stroke[0].stroke_rgbas = np.vstack(
        [multi_stroke[0].stroke_rgbas, multi_stroke[0].stroke_rgbas])
    assert _square_batch_styles(multi_stroke, 1.0, 135.0) is None

    bad_width = _squares()
    bad_width[0].stroke_width = [1, 2]
    assert _square_batch_styles(bad_width, 1.0, 135.0) is None

    bad_shape = _squares()
    bad_shape[0].stroke_rgbas = np.array([[1.0, 0.0, 0.0]])
    assert _square_batch_styles(bad_shape, 1.0, 135.0) is None


def test_flat_viewport_cache_is_per_sync(monkeypatch):
    win = object.__new__(PaintMixin)
    win._batch_ok_cache = {}
    monkeypatch.setattr(paint_mod, "get_viewport", lambda: None)
    assert win._flat_viewport_ok() is True
    assert win._batch_ok_cache["_flat_viewport"] is True

    class _Rotated:
        rotation = object()

    monkeypatch.setattr(paint_mod, "get_viewport", lambda: _Rotated())
    # Same sync keeps the cached answer; a new sync starts with a new dict.
    assert win._flat_viewport_ok() is True
    win._batch_ok_cache = {}
    assert win._flat_viewport_ok() is False
