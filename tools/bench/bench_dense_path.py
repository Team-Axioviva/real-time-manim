#!/usr/bin/env python3
"""Benchmark one dense VMobject path in RTM or ManimCE.

Run each mode with the interpreter that has the matching package:

    python tools/bench_dense_path.py --mode ce  --n 50000
    C:\\...\\.venv-rtm\\Scripts\\python.exe tools/bench_dense_path.py --mode rtm --n 50000

CE uses manim's Camera.capture_mobjects; RTM uses FrameServer.render_frame.
Neither mode reads back pixels or encodes video, so the number is the draw
path only.
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np


def build_points(n: int) -> np.ndarray:
    t = np.linspace(0.0, 40.0 * np.pi, n)
    r = 0.2 + 0.12 * t
    return np.stack([r * np.cos(t), r * np.sin(t), np.zeros_like(t)], axis=1)


def bench_ce(n: int, frames: int, warmup: int) -> float:
    from manim import Scene, VMobject, config

    config.pixel_width = 1920
    config.pixel_height = 1080
    config.frame_rate = 60

    path = VMobject()
    path.set_points_as_corners(build_points(n))
    path.set_stroke(width=1.0, color="#ffffff")
    path.set_fill(opacity=0.0)

    scene = Scene()
    scene.add(path)
    scene.camera.reset()
    for _ in range(warmup):
        scene.camera.capture_mobjects(scene.mobjects)
    start = time.perf_counter()
    for _ in range(frames):
        scene.camera.capture_mobjects(scene.mobjects)
    return (time.perf_counter() - start) / frames


def bench_rtm(n: int, frames: int, warmup: int) -> float:
    from real_time_manim import Scene, VMobject
    from real_time_manim.frames import FrameServer
    from real_time_manim.vulkan_bind import MLWindow

    class Dense(Scene):
        def construct(self):
            win = MLWindow(1920, 1080, hidden=True)
            win.scene = self
            path = VMobject()
            path.set_points_as_corners(build_points(n))
            path.set_stroke(width=1.0, color="#ffffff")
            path.set_fill(opacity=0.0)
            self.add(path)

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
    parser.add_argument("--n", type=int, default=50_000)
    parser.add_argument("--frames", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=2)
    args = parser.parse_args()

    seconds = (bench_ce if args.mode == "ce" else bench_rtm)(
        args.n, args.frames, args.warmup)
    print(json.dumps({
        "mode": args.mode,
        "points": args.n,
        "frames": args.frames,
        "seconds_per_frame": round(seconds, 6),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
