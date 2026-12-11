# -*- coding: utf-8 -*-
"""The 1080p60 byte gate for the output-format work.

The four ``scripts/bench/scene_types_rtm.py`` clips are frozen by md5 in
``output_baselines.py``.  A new size or frame rate is allowed to change those
*new* renders, but the historical 1920x1080@60 file must stay byte-identical.

The constants are checked on every pytest run (pure).  The render-and-compare
pass is opt-in with ``RTM_BASELINE=1`` because it needs a Vulkan device and
takes ~15 s:

    RTM_BASELINE=1 pytest -q tests/test_output_baselines.py
"""
import hashlib
import importlib.util
import json
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from output_baselines import (  # noqa: E402
    BASELINE_CRF,
    BASELINE_FORMAT,
    BASELINE_MD5,
)


def test_the_frozen_constants_are_the_published_values():
    assert BASELINE_MD5 == {
        "heavy": "79e2afba5322c89a0d87ab4b32a4b19b",
        "static": "ab60f62a80014f837b0925176c7c5e8b",
        "text": "36bb0f4a454481b8d9444a59fb1f871a",
        "vector": "69a4245d9e8bdfd36b847b40c02d0aa7",
    }
    assert BASELINE_CRF == 23
    assert BASELINE_FORMAT == {"width": 1920, "height": 1080, "fps": 60}


def _load_bench_scenes():
    path = os.path.join(REPO, "scripts", "bench", "scene_types_rtm.py")
    spec = importlib.util.spec_from_file_location("_rtm_bench_scenes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _md5(path):
    digest = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@pytest.mark.skipif(
    os.environ.get("RTM_BASELINE") != "1",
    reason="set RTM_BASELINE=1 to render the four 1080p60 md5 baselines",
)
@pytest.mark.parametrize("name", sorted(BASELINE_MD5))
def test_1080p60_stays_byte_identical(tmp_path, name):
    from real_time_manim.record import fast_record_scene

    bench = _load_bench_scenes()
    scenes = {"vector": bench.Vector, "heavy": bench.Heavy,
              "text": bench.TextLoad, "static": bench.StaticHeavy}
    out = str(tmp_path / (name + ".mp4"))

    try:
        result = fast_record_scene(
            scenes[name], out,
            width=BASELINE_FORMAT["width"], height=BASELINE_FORMAT["height"],
            fps=BASELINE_FORMAT["fps"], crf=BASELINE_CRF,
            overwrite=True, cleanup=False, verbose=False)
    except FileNotFoundError as exc:              # ffmpeg/native library absent
        pytest.skip(str(exc))
    except RuntimeError as exc:                   # no display / no Vulkan device
        message = str(exc).lower()
        if any(word in message for word in
               ("display", "vulkan", "vulkan_core", "not found")):
            pytest.skip(str(exc))
        raise

    files = result.get("files") or []
    assert files, "the record reported success but wrote no file"
    assert _md5(files[0]) == BASELINE_MD5[name], (
        "%s changed at 1920x1080@60 (crf %d); the output-format work must "
        "leave the historical bytes alone" % (name, BASELINE_CRF))
