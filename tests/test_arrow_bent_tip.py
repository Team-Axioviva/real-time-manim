# -*- coding: utf-8 -*-
"""A bent Arrow (ApplyWave/Homotopy) must still draw its head.

Issue #93: with a non-straight shaft the arrow takes the point path, and the
family walk used to skip ``mob.tip`` anyway (because ``_send_arrow`` normally
draws it).  Under ``_transforming`` the walk did not even run, so a
``DoubleArrow`` lost both tips.  These tests count which mobjects actually
reach ``_send_vmobject``.
"""
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import pytest  # noqa: E402

from manim import Arrow, DoubleArrow, LEFT, RIGHT, UP, DOWN  # noqa: E402

from real_time_manim.animations.apply_wave import ApplyWave  # noqa: E402


def _window():
    try:
        import real_time_manim.vulkan_bind as vb
    except Exception as exc:                       # pragma: no cover
        pytest.skip(f"Vulkan DLL unavailable: {exc}")
    return vb.MLWindow(640, 360)


def _drawn(renderer, mob, transforming=False):
    seen = []
    orig = renderer._send_vmobject

    def wrapped(m, *a, **k):
        seen.append(id(m))
        return orig(m, *a, **k)

    renderer._send_vmobject = wrapped
    try:
        mob._transforming = transforming
        renderer._send(mob)
    finally:
        del mob._transforming
        renderer._send_vmobject = orig
    return seen


def _bend(arrow):
    wave = ApplyWave(arrow, ripples=1, run_time=1.0)
    wave.begin(0)
    wave.interpolate(0.5)
    return arrow


def test_a_bent_arrow_still_draws_its_tip():
    renderer = _window()
    try:
        arrow = Arrow(LEFT * 3, RIGHT * 3)
        _bend(arrow)
        assert not renderer._path_is_a_straight_cubic(arrow)
        seen = _drawn(renderer, arrow)
        assert id(arrow.tip) in seen, "the head is not drawn for a bent Arrow"
    finally:
        renderer.close()


def test_a_bent_double_arrow_draws_both_tips():
    renderer = _window()
    try:
        arrow = DoubleArrow(LEFT * 3 + DOWN, RIGHT * 3 + DOWN)
        _bend(arrow)
        assert not renderer._path_is_a_straight_cubic(arrow)
        seen = _drawn(renderer, arrow)
        assert id(arrow.tip) in seen, "end tip missing"
        assert id(arrow.start_tip) in seen, "start tip missing"
    finally:
        renderer.close()


def test_a_bent_arrow_draws_its_tip_while_transforming():
    """ApplyWave marks the mobject _transforming in real scenes."""
    renderer = _window()
    try:
        arrow = Arrow(LEFT * 3, RIGHT * 3)
        _bend(arrow)
        seen = _drawn(renderer, arrow, transforming=True)
        assert id(arrow.tip) in seen, "transforming branch dropped the head"
    finally:
        renderer.close()


def test_a_bent_double_arrow_draws_both_tips_while_transforming():
    renderer = _window()
    try:
        arrow = DoubleArrow(LEFT * 3 + DOWN, RIGHT * 3 + DOWN)
        _bend(arrow)
        seen = _drawn(renderer, arrow, transforming=True)
        assert id(arrow.tip) in seen and id(arrow.start_tip) in seen
    finally:
        renderer.close()


def test_a_straight_arrow_draws_its_tip_exactly_once():
    renderer = _window()
    try:
        arrow = Arrow(LEFT * 3, RIGHT * 3)
        seen = _drawn(renderer, arrow)
        assert seen.count(id(arrow.tip)) == 1
        seen = _drawn(renderer, arrow, transforming=True)
        assert seen.count(id(arrow.tip)) == 1
    finally:
        renderer.close()
