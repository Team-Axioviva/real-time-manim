# -*- coding: utf-8 -*-
"""Fast paths for the two hottest rotate() costs in dense 2D scenes.

`Mobject.rotate` on a leaf used to ask `get_critical_point(ORIGIN)` (three
min/max walks over the boundary) for a pivot it can read straight from
`self.points`, and `rotation_matrix` sent every Z rotation through scipy's
quaternion round trip.  Both are mathematically identical to the old path;
these tests pin that (and the Z sign convention).
"""
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from manim import Circle, OUT, PI, RIGHT  # noqa: E402
from manim.utils.space_ops import (  # noqa: E402
    normalize,
    rotation_about_z,
    rotation_matrix,
)
from scipy.spatial.transform import Rotation  # noqa: E402


def test_z_rotation_matches_scipy_within_a_ulp():
    for angle in (-3.1, -0.2, 0.0, 0.7, PI, 4.9):
        fast = rotation_matrix(angle, OUT)
        scipy = Rotation.from_rotvec([0.0, 0.0, angle]).as_matrix()
        assert np.array_equal(rotation_matrix(angle, np.array([0, 0, 1])),
                              fast)
        assert np.allclose(fast, scipy, rtol=0.0, atol=5e-16)
        assert np.allclose(fast, rotation_about_z(angle), rtol=0.0,
                           atol=5e-16)


def test_z_axis_sign_is_respected():
    assert np.allclose(rotation_matrix(0.4, np.array([0, 0, -1])),
                       rotation_about_z(-0.4), rtol=0.0, atol=1e-16)
    assert np.array_equal(rotation_matrix(0.0, np.array([0, 0, 0])),
                          np.eye(3))


def test_non_z_axis_still_uses_the_general_rotation():
    axis = np.array([1.0, 2.0, 3.0])
    expected = Rotation.from_rotvec(0.6 * normalize(axis)).as_matrix()
    assert np.array_equal(rotation_matrix(0.6, axis), expected)


def test_leaf_rotate_uses_the_same_bbox_centre():
    mob = Circle(radius=1.0).move_to([2.0, 3.0, 0.0])
    lo = mob.points.min(axis=0)
    hi = mob.points.max(axis=0)
    centre = (lo + hi) / 2.0
    expected = mob.copy()
    expected.rotate(PI / 3.0, about_point=centre)
    mob.rotate(PI / 3.0)
    assert np.array_equal(mob.points, expected.points)
    # The bbox centre is invariant under a rotation about itself.
    after = (mob.points.min(axis=0) + mob.points.max(axis=0)) / 2.0
    assert np.allclose(after, centre, rtol=0.0, atol=1e-12)


def test_group_rotation_is_unchanged():
    from manim import VGroup, Square

    group = VGroup(Square(), Square().shift(RIGHT))
    before = group.get_critical_point(np.zeros(3))
    copy = group.copy()
    group.rotate(PI / 4.0)
    copy.rotate(PI / 4.0, about_point=before)
    for a, b in zip(group.get_family(), copy.get_family()):
        assert np.array_equal(a.points, b.points)


def test_z_leaf_fast_path_calls_native_rotate_and_keeps_idle_sheen(monkeypatch):
    """The leaf Z fast path uses the native helper and matches the matrix path.

    With no active sheen (`sheen_factor == 0`) the direction is not needed for
    rendering; skipping its array allocation avoids 800 allocations a frame on
    dense updater scenes.  A real sheen still gets rotated by the fallback.
    """
    import real_time_manim.manim.mobject.types.vectorized_mobject as vm

    mob = Circle(radius=1.0).move_to([2.0, 3.0, 0.0])
    angle = PI / 3.0
    c, s = float(np.cos(angle)), float(np.sin(angle))
    lo = mob.points.min(axis=0)
    hi = mob.points.max(axis=0)
    centre = (lo + hi) / 2.0
    expected = mob.points.copy()
    expected -= centre
    expected = expected @ np.array([[c, s, 0.0],
                                    [-s, c, 0.0],
                                    [0.0, 0.0, 1.0]])
    expected += centre
    seen = []

    def fake_rotate(points, m00, m01, m10, m11):
        seen.append((m00, m01, m10, m11))
        centre_now = (points.min(axis=0) + points.max(axis=0)) / 2.0
        rel = points - centre_now
        points[:] = np.column_stack([
            m00 * rel[:, 0] + m01 * rel[:, 1] + centre_now[0],
            m10 * rel[:, 0] + m11 * rel[:, 1] + centre_now[1],
            rel[:, 2] + centre_now[2],
        ])
        return True

    monkeypatch.setattr(vm, "rotate_points_z", fake_rotate)
    sheen_before = np.array(mob.sheen_direction, copy=True)
    returned = mob.rotate(angle)
    assert returned is mob
    assert seen == [(c, -s, s, c)]
    assert np.allclose(mob.points, expected, rtol=0.0, atol=1e-12)
    assert np.array_equal(np.asarray(mob.sheen_direction), sheen_before)

    # An explicit pivot must not take the leaf-about-centre fast path.
    seen.clear()
    mob.rotate(angle, about_point=np.zeros(3))
    assert seen == []

    # A real sheen still rotates its direction (slow path or scalar path).
    sheen_mob = Circle(radius=1.0, sheen_factor=0.5)
    sheen_mob.rotate(angle)
    assert not np.allclose(sheen_mob.sheen_direction, [0.0, 0.0, 0.0])
