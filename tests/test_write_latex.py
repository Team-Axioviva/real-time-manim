"""Tests for Write/DrawBorderThenFill on LaTeX mobjects.

The core bug this guards against: for a LaTeX mobject (MathTex) the actual
fill/stroke geometry lives on nested point-bearing descendants (the
VMobjectFromSVGPath glyph leaves inside MathTexPart), NOT on the MathTexPart
container.  DrawBorderThenFill used to set fill/stroke opacity only on the
container, so the glyphs stayed fully filled for the whole animation and the
"outline then fill" hand-writing reveal never happened.

These tests assert the animation state transitions (pure Python, no GPU/DLL):
  - during the border phase (alpha < 0.5) every glyph's fill is suppressed to 0
    while progress ramps through the stroke reveal;
  - during the fill phase (alpha >= 0.5) glyph fill fades back in;
  - finish() restores every glyph's original fill opacity.
"""
import sys
from pathlib import Path

import shutil
import pytest

# Ensure project root is importable so `core.animations.*` resolves.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import real_time_manim.vulkan_bind  # noqa: F401  (registers the MathTex monkeypatch)
from manim import Circle, MathTex, Text, VGroup
from real_time_manim.animations.write import Write

from _latex_ready import LATEX_OK, LATEX_WHY  # noqa: E402

# Every test here builds a Tex/MathTex (directly or through LabeledDot): the
# TeX pipeline shells out to `latex`, so without a TeX install they would fail
# rather than say what is wrong.  Skip with a reason instead (the same rule
# `test_tex_part_grouping.py` already uses).
pytestmark = pytest.mark.skipif(
    not LATEX_OK, reason=LATEX_WHY)


def glyph_fills(mathtex):
    """Collect get_fill_opacity() across every point-bearing leaf glyph."""
    out = []
    for part in mathtex.submobjects:
        for glyph in part.submobjects:
            out.append(float(glyph.get_fill_opacity()))
    return out


def run_write(mob, alpha):
    """Drive a Write animation on `mob` to the given alpha and return it."""
    w = Write(mob)
    w.begin(0)
    mob._vulkan_progress = 0.0
    w.interpolate(alpha)
    return w


def test_write_latex_border_phase_suppresses_glyph_fill():
    mt = MathTex("x^2 + y^2", font_size=48)
    assert len(mt.submobjects) >= 1
    assert all(g.get_fill_opacity() == pytest.approx(1.0) for g in mt.submobjects[0].submobjects)

    run_write(mt, 0.3)

    # Write staggers per point-bearing family member (CE's
    # `get_all_families_zipped`), so with lag the leading glyph is already
    # ahead: the invariant is per GLYPH -- while its own outline is still being
    # drawn, its fill must stay 0 so the hand-writing reveal is visible.  CE at
    # this alpha gives the first glyph fill 0.08 and every other glyph 0.
    fam = list(mt.family_members_with_points())
    for glyph in fam:
        progress = float(getattr(glyph, "_vulkan_progress", 1.0))
        if progress < 1.0 - 1e-9:
            assert glyph.get_fill_opacity() == pytest.approx(0.0)
    assert glyph_fills(mt)[0] == pytest.approx(0.08, abs=0.02)


def test_write_latex_fill_phase_fades_fill_back_in():
    mt = MathTex("x^2 + y^2", font_size=48)
    run_write(mt, 0.75)  # alpha 0.75 >= 0.5 -> fill phase

    # Fill should be partially faded in (between 0 and 1), not fully 0.
    fills = glyph_fills(mt)
    assert all(0.0 < f <= 1.0 for f in fills)


def test_write_latex_finish_restores_fill():
    mt = MathTex("x^2 + y^2", font_size=48)
    w = run_write(mt, 1.0)
    w.finish()

    assert all(f == pytest.approx(1.0) for f in glyph_fills(mt))


def test_write_latex_glyphs_receive_progress_during_border():
    mt = MathTex("x^2 + y^2", font_size=48)
    run_write(mt, 0.15)

    # The progress channel lives on the point-bearing leaves: Write staggers
    # them individually (CE's family order), so at a partial alpha some glyphs
    # are mid-outline and the rest have not started.
    progresses = [float(getattr(g, "_vulkan_progress", -1.0))
                  for g in mt.family_members_with_points()]
    partial = [p for p in progresses if 0.0 < p < 1.0]
    assert partial, progresses
    assert min(progresses) <= 0.0
    # The container must not carry the map the text writer keys on.
    assert getattr(mt, "_letter_alphas", None) is None


def test_write_plain_vmobject_unchanged():
    """Non-LaTeX VMobjects must keep their original behaviour (fill=0 Circle)."""
    c = Circle(radius=1.0)
    assert c.get_fill_opacity() == pytest.approx(0.0)

    w = run_write(c, 0.3)  # border phase
    assert c.get_fill_opacity() == pytest.approx(0.0)

    w.interpolate(1.0)
    w.finish()
    assert c.get_fill_opacity() == pytest.approx(0.0)


def test_write_text_unchanged():
    """Write on plain Text must still produce per-letter fill progression."""
    t = Text("Hello", font_size=48)
    run_write(t, 0.5)

    alphas = getattr(t, "_letter_alphas", None)
    assert alphas is not None
    assert len(alphas) == len(t.submobjects)
    # Letters reveal in order: first letter ahead of the last.
    assert alphas[0] >= alphas[len(t.submobjects) - 1]


def test_write_nested_text_keeps_the_text_channel_but_the_group_does_not():
    """A VGroup of Texts must keep the per-glyph outline reveal.

    Without `_letter_alphas` on each Text root, its glyphs fall back to
    `_send_vmobject`, whose `_is_text` branch skips the synthesized write
    outline -- the line only faded its fill in.  The VGroup itself must not
    carry the map: that would route every later frame through the text writer.
    """
    a = Text("ab", font_size=48)
    b = Text("cd", font_size=48)
    group = VGroup(a, b)
    w = Write(group)
    w.begin(0)
    w.interpolate(0.5)

    assert getattr(group, "_letter_alphas", None) is None
    for text in (a, b):
        alphas = getattr(text, "_letter_alphas", None)
        assert alphas is not None and len(alphas) == len(text.submobjects)
        assert 0.0 < alphas[0] < 1.0

    w.interpolate(1.0)
    w.finish()
    assert getattr(group, "_letter_alphas", None) is None
    assert all(v == pytest.approx(1.0) for v in a._letter_alphas.values())
    assert all(v == pytest.approx(1.0) for v in b._letter_alphas.values())


def _render_dll_call_counts(mathtex, alpha):
    """Render a MathTex at the given Write alpha and capture DLL draw calls.

    Returns (bezier, linestrip, max_stroke_vertex_alpha).  This needs the
    Vulkan DLL, so it is skipped automatically if the renderer can't be
    constructed (CI/headless fallback).
    """
    import real_time_manim.vulkan_bind as vb

    renderer = vb.MLWindow(640, 360)
    counters = {"bezier": 0, "linestrip": 0, "max_vertex_alpha": 0.0,
                "min_vertex_alpha": 1.0,
                "max_width": 0.0, "min_width": float("inf")}

    def _bez(*_a):
        counters["bezier"] += 1
        return 0

    def _ls(*args):
        counters["linestrip"] += 1
        # args: points, per-vertex alphas, num, width, r, g, b, alpha
        alphas = args[1]
        for v in alphas:
            if v > counters["max_vertex_alpha"]:
                counters["max_vertex_alpha"] = v
            counters["min_vertex_alpha"] = min(counters["min_vertex_alpha"], v)
        width = float(args[3])
        counters["max_width"] = max(counters["max_width"], width)
        counters["min_width"] = min(counters["min_width"], width)
        return 0

    renderer.dll.AddBezierPath = _bez
    renderer.dll.AddLineStrip = _ls
    try:
        run_write(mathtex, alpha)
        renderer._send(mathtex)
    finally:
        renderer.close()
    return (counters["bezier"], counters["linestrip"],
            counters["max_vertex_alpha"], counters["max_width"],
            counters["min_width"], counters["min_vertex_alpha"])


def test_write_latex_draws_progressive_stroke_during_border():
    """During the border phase a latex glyph must draw a progressive stroke.

    LaTeX glyphs are filled shapes with no stroke; without a synthesized stroke
    the native fill pops in whole -> Write looks like a fade-in.  This test
    asserts the renderer emits AddLineStrip (progressive outline) calls during
    the border phase with a fully-opaque, 2px stroke, and that the stroke then
    THINS OUT (2px -> 0, staying the glyph color) as the fill fades in -- the
    style interpolation CE's `DrawBorderThenFill` performs, never leaving a dip
    where neither stroke nor fill is shown.
    """
    try:
        import real_time_manim.vulkan_bind as vb  # noqa: F401 (import guard)
    except Exception as e:
        pytest.skip(f"Vulkan DLL unavailable: {e}")

    border_bez, border_ls, border_sa, border_w, _, border_min_sa = _render_dll_call_counts(
        MathTex("x^2 + y^2", font_size=48), 0.3)
    mid_bez, mid_ls, mid_sa, mid_w, mid_min_w, mid_min_sa = _render_dll_call_counts(
        MathTex("x^2 + y^2", font_size=48), 0.65)
    end_bez, end_ls, end_sa, end_w, _, _ = _render_dll_call_counts(
        MathTex("x^2 + y^2", font_size=48), 1.0)

    # Border phase (alpha 0.3): progressive 2px outline, fully opaque.
    assert border_ls > 0, f"expected progressive stroke calls during border, got {border_ls}"
    assert border_sa >= 0.99, f"expected full-opacity stroke during border, got {border_sa}"
    assert border_w == pytest.approx(2.0), f"expected a 2px outline, got {border_w}"

    # Mid fill phase (alpha 0.65): the border is still there but receding.  The
    # native strip takes an integer width, so the fade rides the per-vertex
    # alpha (width stays 2) -- width stepping 2 -> 1 -> 0 made CE's smooth
    # thinning look like the border vanished between two frames.
    assert mid_ls > 0, "expected stroke calls during fill phase"
    assert 0.0 < mid_min_sa < 1.0, f"expected a fading outline, got {mid_min_sa}"
    assert mid_w == pytest.approx(2.0), f"expected a 2px outline, got {mid_w}"

    # End (alpha 1.0): fill complete, outline gone.
    assert end_ls == 0, f"expected no outline at the end, got {end_ls}"

    # Both phases still draw the glyph fills/beziers.
    assert border_bez > 0 and mid_bez > 0 and end_bez > 0
