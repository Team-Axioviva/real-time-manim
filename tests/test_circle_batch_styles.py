# -*- coding: utf-8 -*-
"""Parity of the vectorised circle style gatherer with the scalar helpers."""
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from manim import Circle, YELLOW  # noqa: E402
from real_time_manim.animations import (  # noqa: E402
    get_anim_opacity,
    set_anim_opacity,
)
from real_time_manim.render.util import alpha_max  # noqa: E402
from real_time_manim.window.paint import (  # noqa: E402
    _circle_batch_styles,
    _fill_rgb_i,
    _stroke_w_fast,
)


def _circles():
    mobs = []
    for i in range(5):
        c = Circle(radius=0.1 + 0.01 * i)
        c.set_fill(YELLOW if i % 2 else "#17B6CF", 0.25 + 0.1 * i)
        c.set_stroke("#FF0000" if i == 2 else YELLOW, width=1 + i, opacity=0.6)
        mobs.append(c)
    return mobs


def test_fast_style_gather_matches_scalar_helpers():
    mobs = _circles()
    set_anim_opacity(mobs[1], 0.4)
    try:
        px_scale = 1.75
        got = _circle_batch_styles(mobs, px_scale)
        assert got is not None
        px, r, g, b, alphas, fill_rgb, fill_alpha = got

        exp_px = np.array([_stroke_w_fast(m) * px_scale for m in mobs])
        srgbas = np.stack([np.asarray(m.stroke_rgbas[0], dtype=float)
                           for m in mobs])
        exp_so = np.array([alpha_max(m.stroke_rgbas) for m in mobs])
        exp_anim = np.array([get_anim_opacity(m) for m in mobs])
        exp_r = (srgbas[:, 0] * 255).astype(np.int64)
        exp_g = (srgbas[:, 1] * 255).astype(np.int64)
        exp_b = (srgbas[:, 2] * 255).astype(np.int64)
        exp_fill = np.array([_fill_rgb_i(m) for m in mobs], dtype=np.int64)
        exp_fo = np.array([alpha_max(m.fill_rgbas)
                           if len(m.fill_rgbas) else 0.0 for m in mobs])

        assert np.array_equal(px, exp_px)
        assert np.array_equal(r, exp_r)
        assert np.array_equal(g, exp_g)
        assert np.array_equal(b, exp_b)
        assert np.array_equal(alphas, exp_anim * exp_so)
        assert np.array_equal(fill_rgb, exp_fill)
        assert np.array_equal(fill_alpha, exp_anim * exp_fo)
    finally:
        for m in mobs:
            set_anim_opacity(m, 1.0)


def test_unusual_style_arrays_fall_back():
    mobs = _circles()
    assert _circle_batch_styles(mobs, 1.0) is not None

    multi_stroke = _circles()
    multi_stroke[0].stroke_rgbas = np.vstack([multi_stroke[0].stroke_rgbas,
                                              multi_stroke[0].stroke_rgbas])
    assert _circle_batch_styles(multi_stroke, 1.0) is None

    multi_fill = _circles()
    multi_fill[0].fill_rgbas = np.vstack([multi_fill[0].fill_rgbas,
                                          multi_fill[0].fill_rgbas])
    assert _circle_batch_styles(multi_fill, 1.0) is None

    empty_fill = _circles()
    empty_fill[0].fill_rgbas = np.empty((0, 4))
    assert _circle_batch_styles(empty_fill, 1.0) is None

    bad_width = _circles()
    bad_width[0].stroke_width = [1, 2]
    assert _circle_batch_styles(bad_width, 1.0) is None

    bad_shape = _circles()
    bad_shape[0].stroke_rgbas = np.array([[1.0, 0.0, 0.0]])
    assert _circle_batch_styles(bad_shape, 1.0) is None
