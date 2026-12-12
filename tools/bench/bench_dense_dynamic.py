#!/usr/bin/env python3
"""Benchmark dense scenes whose geometry changes every frame.

The static harness replays cached paint calls; this one mutates the mobjects
before each timed draw so the cache signature changes.  Mutation time is
excluded from both renderers.

    python tools/bench_dense_dynamic.py --mode ce  --case move_quads --n 2000
    C:\\...\\.venv-rtm\\Scripts\\python.exe tools/bench_dense_dynamic.py --mode rtm --case move_quads --n 2000
"""
from __future__ import annotations

import argparse
import json
import math
import time

import numpy as np

from bench_dense_cases import build


def mutate(case, mobs, frame):
    ang = 0.002 * (frame + 1)
    c, s = math.cos(ang), math.sin(ang)
    fade = 0.55 + 0.4 * ((frame % 3) / 2.0)
    for mob in mobs:
        leaves = (mob.get_family() if getattr(mob, 'submobjects', None)
                  else (mob,))
        for leaf in leaves:
            pts = leaf.points
            if len(pts) == 0:
                continue
            if case.startswith('rotate'):
                x = pts[:, 0].copy()
                y = pts[:, 1].copy()
                pts[:, 0] = x * c - y * s
                pts[:, 1] = x * s + y * c
            elif case.startswith('fade'):
                for name in ('fill_rgbas', 'stroke_rgbas'):
                    arr = getattr(leaf, name, None)
                    if arr is not None and len(arr):
                        arr[:, 3] = fade
            else:
                pts[:, 0] += 0.01


def bench_ce(case: str, n: int, frames: int, warmup: int) -> float:
    import manim
    from manim import DEGREES, Scene, ThreeDScene, config

    config.pixel_width = 1920
    config.pixel_height = 1080
    config.frame_rate = 60
    config.disable_caching = True

    if case in ('move_cubes', 'move_surface', 'rotate_surface'):
        scene = ThreeDScene()
        scene.camera.set_phi(60 * DEGREES)
        scene.camera.set_theta(30 * DEGREES)
    else:
        scene = Scene()
    mobs = build(manim, case.replace('move_', '').replace('rotate_', '').replace('fade_', ''),
                 n)
    scene.add(*mobs)
    scene.camera.reset()
    for i in range(warmup):
        mutate(case, mobs, i)
        scene.camera.capture_mobjects(scene.mobjects)
    total = 0.0
    for i in range(frames):
        mutate(case, mobs, warmup + i)
        t0 = time.perf_counter()
        scene.camera.capture_mobjects(scene.mobjects)
        total += time.perf_counter() - t0
    return total / frames


def bench_rtm(case: str, n: int, frames: int, warmup: int) -> float:
    import real_time_manim as rtm
    from real_time_manim import DEGREES, Scene, ThreeDScene
    from real_time_manim.frames import FrameServer
    from real_time_manim.vulkan_bind import MLWindow

    base_case = case.replace('move_', '').replace('rotate_', '').replace('fade_', '')
    base = (ThreeDScene if case in ('move_cubes', 'move_surface',
                                    'rotate_surface') else Scene)

    class Dense(base):
        def construct(self):
            win = MLWindow(1920, 1080, hidden=True)
            win.scene = self
            if base is ThreeDScene:
                self.set_camera_orientation(phi=60 * DEGREES,
                                            theta=30 * DEGREES)
            self.dense_mobs = build(rtm, base_case, n)
            self.add(*self.dense_mobs)

    server = FrameServer(Dense, hidden=True)
    mobs = server.scene.dense_mobs
    try:
        for i in range(warmup):
            mutate(case, mobs, i)
            server.render_frame(0.0)
        total = 0.0
        for i in range(frames):
            mutate(case, mobs, warmup + i)
            t0 = time.perf_counter()
            server.render_frame(0.0)
            total += time.perf_counter() - t0
        return total / frames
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
