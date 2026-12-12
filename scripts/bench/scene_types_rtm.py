"""RTM side of the RTM-vs-CE speed comparison (same workloads)."""
from __future__ import annotations

import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import real_time_manim as rtm  # noqa: E402  (must precede any manim import)
from real_time_manim import (  # noqa: E402
    BLUE, GREY, RED, WHITE, YELLOW, Circle, Rotate, Scene, Square, Text, Wait,
)
from real_time_manim.record import fast_record_scene  # noqa: E402
from real_time_manim.vulkan_bind import MLWindow  # noqa: E402

OUT = os.path.join(ROOT, "out", "bench", "scene_types", "rtm")
# Clip length: `BENCH_SECONDS` (default 4 s = 240 frames at 60 fps).
SECONDS = float(os.environ.get("BENCH_SECONDS", "4"))


class Vector(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)
        win.scene = self
        self.always_update_mobjects = True
        for i in range(120):
            sq = Square(side_length=0.45, color=BLUE).set_fill(BLUE, 0.55)
            sq.move_to([-6.2 + (i % 20) * 0.66, 2.4 - (i // 20) * 1.05, 0])
            sq.add_updater(lambda m, dt: m.rotate(dt * 0.9))
            self.add(sq)
        title = Text("vector workload", font="Cambria", font_size=34, color=WHITE)
        title.to_corner([-1, 1, 0], buff=0.5)
        cap = Text("120 squares, 20 labels", font="Cambria", font_size=22, color=GREY)
        cap.to_corner([-1, -1, 0], buff=0.5)
        self.add(title, cap)
        win.play(Wait(SECONDS))
        win.close()


class Heavy(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)
        win.scene = self
        self.always_update_mobjects = True
        for i in range(800):
            c = Circle(radius=0.06, color=YELLOW).set_fill(YELLOW, 0.8)
            r = 0.35 + 0.028 * (i % 40)
            a = i * 0.618 * 2 * np.pi
            c.move_to([r * np.cos(a), r * np.sin(a), 0])
            c.add_updater(lambda m, dt: m.rotate(dt * 0.7))
            self.add(c)
        cap = Text("800 circles", font="Cambria", font_size=22, color=GREY)
        cap.to_corner([-1, -1, 0], buff=0.5)
        self.add(cap)
        win.play(Wait(SECONDS))
        win.close()


class TextLoad(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)
        win.scene = self
        self.always_update_mobjects = True
        words = ["the same rule, at every scale",
                 "z_{n+1} = (|x| + i|y|)^2 + c",
                 "magnification  x 128",
                 "c = -1.75250 -0.02400 i"]
        for i in range(10):
            t = Text(words[i % len(words)], font="Cambria", font_size=24,
                     color=WHITE if i % 2 else GREY)
            t.move_to([-5.2 + (i % 2) * 5.2, 3.2 - (i // 2) * 1.4, 0])
            t.add_updater(lambda m, dt: m.shift([0, 0.004 * dt * 60, 0]))
            self.add(t)
        win.play(Wait(SECONDS))
        win.close()


class StaticHeavy(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)
        win.scene = self
        for i in range(1200):
            sq = Square(side_length=0.16, color=BLUE).set_fill(
                BLUE if i % 3 else YELLOW, 0.55)
            sq.move_to([-6.6 + (i % 40) * 0.335, 3.5 - (i // 40) * 0.31, 0])
            self.add(sq)
        for i in range(8):
            t = Text("label %d" % i, font="Cambria", font_size=22,
                     color=GREY if i % 2 else WHITE)
            t.move_to([-5.6 + (i % 2) * 6.0, 3.1 - (i // 2) * 1.9, 0])
            self.add(t)
        big = Square(side_length=2.4, color=RED).set_fill(RED, 0.5)
        self.add(big)
        win.play(Rotate(big, angle=2 * np.pi, run_time=SECONDS))
        win.close()


def render_rtm(cls, name, width=1920, height=1080, fps=60):
    """Render one workload with RTM's best settings.

    ``RTM_JOBS`` picks the worker processes (``auto``/1/4/8) -- the only knob
    that uses more than one core.  ``RTM_CRF`` should match CE's fixed 23 for a
    like-for-like encode; omit it to keep RTM's default (18).
    ``width``/``height``/``fps`` are the ``--size``/``--fps`` override; the
    default 1920x1080@60 is the byte-stable baseline.
    """
    os.makedirs(OUT, exist_ok=True)
    jobs_env = os.environ.get("RTM_JOBS")
    jobs = None
    if jobs_env:
        jobs = jobs_env if jobs_env == "auto" else int(jobs_env)
    crf = os.environ.get("RTM_CRF")
    crf = int(crf) if crf else None
    t0 = time.time()
    result = fast_record_scene(cls, os.path.join(OUT, name + ".mp4"),
                               width=width, height=height, fps=fps,
                               overwrite=True, cleanup=False, verbose=False,
                               jobs=jobs, crf=crf)
    dt = time.time() - t0
    frames = int(result.get("frames") or 0)
    per_frame = (dt / frames * 1000.0) if frames else 0.0
    print("[rtm] %-8s %.2f s  (%.0f ms/frame, %d frames, %dx%d@%d)"
          % (name, dt, per_frame, frames, width, height, fps))
    return dt


def main(argv=None):
    import argparse

    from real_time_manim.output_format import parse_size

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("which", nargs="?", default="all",
                        help="vector / heavy / text / static / all")
    parser.add_argument("--size", default="1920x1080",
                        help="output size WxH (default 1920x1080)")
    parser.add_argument("--fps", type=int, default=60,
                        help="output frame rate (default 60)")
    args = parser.parse_args(argv)
    width, height = parse_size(args.size)

    scenes = {"vector": Vector, "heavy": Heavy, "text": TextLoad,
              "static": StaticHeavy}
    for name in ("vector", "heavy", "text", "static"):
        if args.which not in ("all", name):
            continue
        render_rtm(scenes[name], name, width, height, args.fps)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
