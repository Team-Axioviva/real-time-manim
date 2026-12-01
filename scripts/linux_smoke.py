"""Headless smoke test for the Linux backend.

Runs under Xvfb (or a real display) with a software Vulkan ICD:

    xvfb-run -a python scripts/linux_smoke.py

Checks that a scene builds, that the window stays hidden for offline work, and
that a frame actually contains pixels instead of the black default.
"""
from __future__ import annotations

import pathlib
import sys

from real_time_manim import Scene, Text, Square, UP, WHITE
from real_time_manim.frames import FrameServer
from real_time_manim.vulkan_bind import MLWindow, Create, Wait

OUT = pathlib.Path(__file__).resolve().parent.parent / "out" / "linux-smoke"


class Smoke(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)
        win.scene = self
        title = Text("linux", font_size=72).to_edge(UP, buff=0.8)
        win.play(Create(title), run_time=0.4)
        square = Square(side_length=3, color=WHITE)
        win.play(Create(square), run_time=0.4)
        win.play(Wait(0.2))
        win.close()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    server = FrameServer(Smoke)
    print(f"duration={server.duration:.2f}s hidden={server.window.hidden} "
          f"frames={server.frame_times(60).__len__()}")
    if not server.window.hidden:
        print("error: FrameServer revealed a window; offline work must stay hidden")
        return 1

    target = OUT / "frame.png"
    server.save_frame(0.6, str(target))
    server.close()

    from PIL import Image

    image = Image.open(target).convert("L")
    bright = sum(1 for value in image.get_flattened_data() if value > 40)
    print(f"saved {target} {image.size} bright-pixels={bright}")
    if image.size != (1920, 1080):
        print(f"error: unexpected frame size {image.size}")
        return 1
    if bright < 1000:
        print("error: the frame is (nearly) blank")
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
