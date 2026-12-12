#!/usr/bin/env python3
"""Benchmark several dense-geometry cases in RTM or ManimCE.

Run one case per process (RTM allows one MLWindow per process):

    python tools/bench_dense_cases.py --mode ce  --case triangles --n 5000
    C:\\...\\.venv-rtm\\Scripts\\python.exe tools/bench_dense_cases.py --mode rtm --case triangles --n 5000

CE uses manim's Camera.capture_mobjects; RTM uses FrameServer.render_frame.
Neither mode reads back pixels or encodes video, so the number is the draw
path only.
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np


def spiral(n: int) -> np.ndarray:
    t = np.linspace(0.0, 40.0 * np.pi, n)
    r = 0.2 + 0.12 * t
    return np.stack([r * np.cos(t), r * np.sin(t), np.zeros_like(t)], axis=1)


def ring(n: int, radius: float = 3.0) -> np.ndarray:
    t = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    return np.stack([radius * np.cos(t), radius * np.sin(t),
                     np.zeros(n)], axis=1)


def grid_positions(n: int, aspect: float = 16.0 / 9.0):
    cols = int(np.ceil(np.sqrt(n * aspect)))
    rows = int(np.ceil(n / cols))
    xs = (np.arange(cols) + 0.5) / cols * 12.0 - 6.0
    ys = (np.arange(rows) + 0.5) / rows * 6.8 - 3.4
    out = np.array([[x, y] for y in ys for x in xs])
    return out[:n]


def build(mod, case: str, n: int):
    """Build the same geometry with either manim package."""
    if case == "stroke":
        mob = mod.VMobject()
        mob.set_points_as_corners(spiral(n))
        mob.set_stroke(width=1.0, color="#ffffff")
        mob.set_fill(opacity=0.0)
        return [mob]

    if case == "fill":
        pts = ring(n)
        pts = np.vstack([pts, pts[:1]])
        mob = mod.VMobject()
        mob.set_points_as_corners(pts)
        mob.set_fill(color="#58C4DD", opacity=1.0)
        mob.set_stroke(width=0.0)
        return [mob]

    if case == "triangles":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        base = np.array([[0.0, h], [-h, -h], [h, -h], [0.0, h]])
        mobs = []
        for i, (x, y) in enumerate(pos):
            pts = base + (x, y)
            m = mod.VMobject()
            m.set_points_as_corners(np.column_stack(
                [pts, np.zeros(len(pts))]))
            m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=1.0)
            m.set_stroke(width=0.0)
            mobs.append(m)
        return mobs

    if case == "quads":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        base = np.array([[-h, -h], [h, -h], [h, h], [-h, h], [-h, -h]])
        mobs = []
        for i, (x, y) in enumerate(pos):
            pts = base + (x, y)
            m = mod.VMobject()
            m.set_points_as_corners(np.column_stack(
                [pts, np.zeros(len(pts))]))
            m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=0.8)
            m.set_stroke(width=1.0, color="#ffffff")
            mobs.append(m)
        return mobs

    if case == "circles":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Circle(radius=h, stroke_width=1.0,
                           color=("#58C4DD" if i % 2 else "#FC6255"))
            m.set_fill(opacity=0.0)
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "lines":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Line([x - h, y - h, 0.0], [x + h, y + h, 0.0],
                         stroke_width=1.0,
                         color=("#58C4DD" if i % 2 else "#FC6255"))
            mobs.append(m)
        return mobs

    if case in ("surface", "surface3d"):
        if case == "surface3d":
            def param(u, v):
                return np.array([u, v, 0.45 * np.sin(u) * np.cos(v)])
        else:
            def param(u, v):
                return np.array([u, v, 0.0])
        surf = mod.Surface(
            param,
            u_range=(-3.0, 3.0), v_range=(-2.0, 2.0),
            resolution=(int(n), int(n)),
            fill_opacity=1.0, stroke_width=0.0,
        )
        surf.set_fill(color="#58C4DD", opacity=1.0)
        for face in surf.list_of_faces:
            face.shade_in_3d = False
        return [surf]

    if case == "dashes":
        mob = mod.DashedVMobject(mod.Circle(radius=3.0),
                                 num_dashes=n, stroke_width=1.0,
                                 color="#ffffff")
        return [mob]

    if case == "text":
        mob = mod.Text("The quick brown fox jumps over the lazy dog. " * n)
        mob.set_stroke(width=0.0)
        mob.set_fill(color="#ffffff", opacity=1.0)
        return [mob]

    if case == "points":
        pos = grid_positions(n)
        mob = mod.PMobject()
        mob.add_points([np.array([x, y, 0.0]) for x, y in pos])
        return [mob]

    if case == "curved":
        t = np.linspace(0.0, 8.0 * np.pi, n)
        r = 0.5 + 0.1 * t
        pts = np.stack([r * np.cos(t), r * np.sin(t), np.zeros_like(t)],
                       axis=1)
        pts -= pts.mean(axis=0)
        pts *= 0.1
        mob = mod.VMobject()
        mob.set_points_smoothly(pts)
        mob.set_stroke(width=1.0, color="#ffffff")
        mob.set_fill(opacity=0.0)
        return [mob]

    if case == "arcs":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Arc(radius=h, start_angle=0.0, angle=np.pi / 2.0,
                        arc_center=[x, y, 0.0], stroke_width=1.0,
                        color=("#58C4DD" if i % 2 else "#FC6255"))
            mobs.append(m)
        return mobs

    if case == "ellipses":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Ellipse(width=1.8 * h, height=h,
                            stroke_width=1.0,
                            color=("#58C4DD" if i % 2 else "#FC6255"))
            m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=0.8)
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "polygons":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            verts = []
            for k in range(6):
                a = 2.0 * np.pi * k / 6.0
                verts.append([x + h * np.cos(a), y + h * np.sin(a), 0.0])
            m = mod.Polygon(*verts, stroke_width=1.0,
                            color=("#58C4DD" if i % 2 else "#FC6255"))
            m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=0.8)
            mobs.append(m)
        return mobs

    if case == "cubes":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Cube(side_length=1.6 * h,
                         fill_color=("#58C4DD" if i % 2 else "#FC6255"),
                         fill_opacity=0.7,
                         stroke_width=1.0, stroke_color="#ffffff")
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "spheres":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Sphere(radius=1.4 * h, resolution=(8, 8),
                           fill_color=("#58C4DD" if i % 2 else "#FC6255"),
                           fill_opacity=1.0, stroke_width=0.0)
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "dashline":
        mob = mod.DashedLine([-6.0, 0.0, 0.0], [6.0, 0.0, 0.0],
                             dash_length=12.0 / max(1, n),
                             dashed_ratio=0.5, stroke_width=1.0,
                             color="#ffffff")
        return [mob]

    if case == "nested":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        quads = []
        for i, (x, y) in enumerate(pos):
            m = mod.VMobject()
            m.set_points_as_corners(np.array([
                [x - h, y - h, 0], [x + h, y - h, 0],
                [x + h, y + h, 0], [x - h, y + h, 0],
                [x - h, y - h, 0]]))
            m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=0.8)
            m.set_stroke(width=1.0, color="#ffffff")
            quads.append(m)
        groups = [mod.VGroup(*quads[k:k + 100])
                  for k in range(0, len(quads), 100)]
        return [mod.VGroup(*groups)]

    if case == "gradient":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for x, y in pos:
            m = mod.VMobject()
            m.set_points_as_corners(np.array([
                [x - h, y - h, 0], [x + h, y - h, 0],
                [x + h, y + h, 0], [x - h, y + h, 0],
                [x - h, y - h, 0]]))
            m.set_color_by_gradient("#58C4DD", "#FC6255")
            m.set_fill(opacity=0.9)
            m.set_stroke(width=1.0, color="#ffffff")
            mobs.append(m)
        return mobs

    if case == "labels":
        labels = []
        pos = grid_positions(n)
        for x, y in pos:
            t = mod.Text("label")
            t.scale(0.16)
            t.move_to([x, y, 0.0])
            labels.append(t)
        return labels

    if case == "squares":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Square(side_length=1.8 * h,
                           fill_color=("#58C4DD" if i % 2 else "#FC6255"),
                           fill_opacity=0.8, stroke_width=1.0,
                           stroke_color="#ffffff")
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "filled_circles":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Circle(radius=h, stroke_width=1.0,
                           color=("#58C4DD" if i % 2 else "#FC6255"))
            m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=0.8)
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "dots":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Dot(radius=0.45 * h,
                        color=("#58C4DD" if i % 2 else "#FC6255"))
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "arrows":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            if i % 2:
                a, b = [x - h, y - h, 0.0], [x + h, y + h, 0.0]
            else:
                a, b = [x + h, y - h, 0.0], [x - h, y + h, 0.0]
            m = mod.Arrow(a, b, buff=0.0, stroke_width=1.0,
                          color=("#58C4DD" if i % 2 else "#FC6255"))
            mobs.append(m)
        return mobs

    if case == "wire_surface":
        surf = mod.Surface(
            lambda u, v: np.array([u, v, 0.35 * np.sin(u) * np.cos(v)]),
            u_range=(-3.0, 3.0), v_range=(-2.0, 2.0),
            resolution=(int(n), int(n)),
            fill_opacity=0.0, stroke_width=1.0,
            stroke_color="#58C4DD",
        )
        return [surf]

    if case == "axes_numbers":
        mob = mod.NumberLine(x_range=(0, max(1, n)), length=12.0,
                             include_numbers=True, font_size=10,
                             stroke_width=1.0)
        return [mob]

    if case in ("arrows_circle_filled", "arrows_circle"):
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        tip = (mod.ArrowCircleFilledTip if case == "arrows_circle_filled"
               else mod.ArrowCircleTip)
        mobs = []
        for i, (x, y) in enumerate(pos):
            a, b = [x - h, y - h, 0.0], [x + h, y + h, 0.0]
            m = mod.Arrow(a, b, buff=0.0, stroke_width=1.0,
                          color=("#58C4DD" if i % 2 else "#FC6255"),
                          tip_shape=tip)
            mobs.append(m)
        return mobs

    if case == "lines3d":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Line3D([x - h, y - h, 0.0], [x + h, y + h, 0.0],
                           color=("#58C4DD" if i % 2 else "#FC6255"),
                           thickness=0.02)
            mobs.append(m)
        return mobs

    if case == "arrows3d":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            m = mod.Arrow3D([x - h, y - h, 0.0], [x + h, y + h, 0.0],
                            color=("#58C4DD" if i % 2 else "#FC6255"),
                            thickness=0.01)
            mobs.append(m)
        return mobs

    if case == "math":
        pos = grid_positions(n)
        mobs = []
        for x, y in pos:
            m = mod.MathTex(r"x^2+y^2")
            m.scale(0.16)
            m.move_to([x, y, 0.0])
            mobs.append(m)
        return mobs

    if case == "mixed_overlap":
        per = max(1, n // 3)
        pos = grid_positions(per)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (per * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            ln = mod.Line([x - h, y - h, 0.0], [x + h, y + h, 0.0],
                          stroke_width=1.0,
                          color=("#58C4DD" if i % 2 else "#FC6255"))
            ci = mod.Circle(radius=h, stroke_width=1.0,
                            color=("#F7D96F" if i % 2 else "#9A72AC"))
            ci.move_to([x, y, 0.0])
            ci.set_fill(opacity=0.0)
            q = mod.VMobject()
            q.set_points_as_corners(np.array([
                [x - h, y - h, 0], [x + h, y - h, 0],
                [x + h, y + h, 0], [x - h, y + h, 0],
                [x - h, y - h, 0]]))
            q.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                       opacity=0.8)
            q.set_stroke(width=1.0, color="#ffffff")
            mobs.extend((ln, ci, q))
        return mobs

    if case == "mixed":
        pos = grid_positions(n)
        h = 0.5 * np.sqrt(12.0 * 6.8 / (n * (16.0 / 9.0))) * 0.9
        mobs = []
        for i, (x, y) in enumerate(pos):
            if i % 3 == 0:
                m = mod.Line([x - h, y - h, 0.0], [x + h, y + h, 0.0],
                             stroke_width=1.0,
                             color=("#58C4DD" if i % 2 else "#FC6255"))
            elif i % 3 == 1:
                m = mod.Circle(radius=h, stroke_width=1.0,
                               color=("#F7D96F" if i % 2 else "#9A72AC"))
                m.move_to([x, y, 0.0])
                m.set_fill(opacity=0.0)
            else:
                m = mod.VMobject()
                m.set_points_as_corners(np.array([
                    [x - h, y - h, 0], [x + h, y - h, 0],
                    [x + h, y + h, 0], [x - h, y + h, 0],
                    [x - h, y - h, 0]]))
                m.set_fill(color=("#58C4DD" if i % 2 else "#FC6255"),
                           opacity=0.8)
                m.set_stroke(width=1.0, color="#ffffff")
            mobs.append(m)
        return mobs

    if case == "numberline":
        mob = mod.NumberLine(x_range=(0, max(1, n)),
                             length=12.0, include_numbers=False,
                             stroke_width=1.0)
        return [mob]

    raise SystemExit("unknown case %r" % case)


def bench_ce(case: str, n: int, frames: int, warmup: int) -> float:
    import manim
    from manim import DEGREES, Scene, ThreeDScene, config

    config.pixel_width = 1920
    config.pixel_height = 1080
    config.frame_rate = 60
    config.disable_caching = True

    if case in ("surface3d", "cubes", "spheres", "wire_surface",
                "lines3d", "arrows3d"):
        scene = ThreeDScene()
        scene.camera.set_phi(60 * DEGREES)
        scene.camera.set_theta(30 * DEGREES)
    else:
        scene = Scene()
    scene.add(*build(manim, case, n))
    scene.camera.reset()
    for _ in range(warmup):
        scene.camera.capture_mobjects(scene.mobjects)
    start = time.perf_counter()
    for _ in range(frames):
        scene.camera.capture_mobjects(scene.mobjects)
    return (time.perf_counter() - start) / frames


def bench_rtm(case: str, n: int, frames: int, warmup: int) -> float:
    import real_time_manim as rtm
    from real_time_manim import DEGREES, Scene, ThreeDScene
    from real_time_manim.frames import FrameServer
    from real_time_manim.vulkan_bind import MLWindow

    base = (ThreeDScene if case in ("surface3d", "cubes", "spheres",
                                    "wire_surface", "lines3d", "arrows3d")
            else Scene)

    class Dense(base):
        def construct(self):
            win = MLWindow(1920, 1080, hidden=True)
            win.scene = self
            if case in ("surface3d", "cubes", "spheres", "wire_surface",
                        "lines3d", "arrows3d"):
                self.set_camera_orientation(phi=60 * DEGREES,
                                            theta=30 * DEGREES)
            self.add(*build(rtm, case, n))

    server = FrameServer(Dense, hidden=True)
    try:
        for _ in range(warmup):
            server.render_frame(0.0)
        start = time.perf_counter()
        for _ in range(frames):
            server.render_frame(0.0)
        return (time.perf_counter() - start) / frames
    finally:
        server.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("ce", "rtm"), required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--n", type=int, required=True)
    parser.add_argument("--frames", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=2)
    args = parser.parse_args()

    seconds = (bench_ce if args.mode == "ce" else bench_rtm)(
        args.case, args.n, args.frames, args.warmup)
    print(json.dumps({
        "mode": args.mode,
        "case": args.case,
        "n": args.n,
        "frames": args.frames,
        "seconds_per_frame": round(seconds, 6),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
