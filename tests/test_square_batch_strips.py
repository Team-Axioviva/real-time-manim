# -*- coding: utf-8 -*-
"""`_send_square_batch` batches outline strips through AddLineStrips.

A run of rotated Squares used to emit one AddPolygon plus one AddLineStrip per
stroke layer per square (and recomputed `_stroke_layers` for every square).
The batched path must submit the same fill polygons and the same outline
strips, in the same order, in one AddLineStrips call.
"""
import os
import sys
import types

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from manim import PI, Square  # noqa: E402
from real_time_manim.camera_state import set_viewport  # noqa: E402
from real_time_manim.window.paint import PaintMixin  # noqa: E402


class _DLL:
    def __init__(self):
        self.polygons = []
        self.strips = []
        self.batches = []

    def AddPolygon(self, *args):
        self.polygons.append(args)

    def AddLineStrip(self, *args):
        self.strips.append(args)


class _Window(PaintMixin):
    win_w, win_h = 1920, 1080

    def __init__(self):
        self.dll = _DLL()
        self._native_dll = self.dll
        self.layer_calls = 0
        self._batch_strips = None

    def _fill_color(self, mob):
        return (10, 20, 30)

    def _stroke_color(self, mob):
        return (40, 50, 60)

    def _stroke_width(self, mob):
        return 4.0

    def _stroke_layers(self, px, alpha):
        self.layer_calls += 1
        # Two layers exercise the strip index / colour expansion.
        return ((3, alpha), (2, alpha * 0.5))

    def _add_line_strips(self, count, points, npoints, idx, widths, rgbs, alphas):
        self._batch_strips = (
            count, npoints,
            [int(idx[i]) for i in range(count)],
            [int(widths[i]) for i in range(count)],
            [int(rgbs[3 * i + k]) for i in range(count) for k in range(3)],
            [float(alphas[i]) for i in range(count)],
        )


def _squares():
    a = Square(side_length=1.0).shift([-2.0, 0.0, 0.0]).rotate(0.3)
    b = Square(side_length=0.6).shift([2.0, 0.5, 0.0]).rotate(-0.7)
    return [a, b]


def test_square_batch_uses_one_add_line_strips_call():
    set_viewport(None)
    win = _Window()
    win._send_square_batch(_squares(), a=1.0)
    assert len(win.dll.polygons) == 2
    # `_stroke_layers` is consulted once per distinct (width, alpha) key,
    # not once per square.
    assert win.layer_calls == 1
    count, npoints, idx, widths, rgbs, alphas = win._batch_strips
    assert (count, npoints) == (4, 5)
    assert idx == [0, 0, 1, 1]
    assert widths == [3, 2, 3, 2]
    assert rgbs == [40, 50, 60] * 4
    assert np.allclose(alphas, [1.0, 0.5, 1.0, 0.5])
    assert not win.dll.strips       # no per-square fallback calls


def test_square_batch_falls_back_without_native_batch():
    set_viewport(None)
    win = _Window()
    win._add_line_strips = None
    win._send_square_batch(_squares(), a=1.0)
    assert len(win.dll.polygons) == 2
    assert len(win.dll.strips) == 4
    assert [s[3] for s in win.dll.strips] == [3, 2, 3, 2]
    assert all(s[2] == 5 for s in win.dll.strips)
