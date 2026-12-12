# -*- coding: utf-8 -*-
"""`scripts/wiki_parity.py` -- the whole-wiki RTM-vs-CE sweep.

The sweep itself needs the wiki's checked-in clips plus the generated
`ManimCE output/` twins (gitignored), so CI can only test its *rules*:

* how a clip finds its twin -- the wiki uses three naming conventions
  (`<name>-manimce.mp4`, a doubled page prefix, and a fragment left in
  `final/<page>/`), and a miss silently halves the coverage;
* that two clips with the same frame count diff to 0 when identical and to a
  positive number when they differ, so a broken decode cannot read as "clean";
* that a frame-count difference is *reported*, not truncated away;
* how an unpaired clip is explained (legacy `sample.mp4`, stray, no twin
  script, twin script produced nothing).

The metric is the per-frame mean absolute RGB difference at 480x270; the wiki
README quotes the same number, and the sweep's own acceptance line is "no frame
over 4.0".
"""
import importlib.util
import os
import shutil
import subprocess

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "scripts", "wiki_parity.py")


def _load():
    spec = importlib.util.spec_from_file_location("wiki_parity", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


parity = _load()


def _clip(path, seconds=1, size="64x36", rate=10):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi",
         "-i", "testsrc=size=%s:rate=%d:duration=%s" % (size, rate, seconds),
         "-pix_fmt", "yuv420p", "-y", path], check=True)
    return path


# -- pairing ---------------------------------------------------------------

def _tree(tmp_path):
    assets = tmp_path / "01-页" / "assets"
    (assets / "RTM output").mkdir(parents=True)
    (assets / "ManimCE output").mkdir()
    (assets / "RTM code").mkdir()
    (assets / "ManimCE code").mkdir()
    (assets / "RTM code" / "01-页.py").write_text("SCENES = []\n", encoding="utf-8")
    return assets


def test_exact_twin_wins(tmp_path):
    assets = _tree(tmp_path)
    rtm = assets / "RTM output" / "01-页-a.mp4"
    rtm.write_bytes(b"")
    (assets / "ManimCE output" / "01-页-a-manimce.mp4").write_bytes(b"")
    ce, how = parity.resolve_twin(str(rtm))
    assert how == "exact" and ce.endswith("01-页-a-manimce.mp4")


def test_doubled_page_prefix_is_found_by_suffix(tmp_path):
    """The CE renderer wrote `<page>-<name>-manimce.mp4`; same clip."""
    assets = _tree(tmp_path)
    rtm = assets / "RTM output" / "01-页-a.mp4"
    rtm.write_bytes(b"")
    (assets / "ManimCE output" / "01-页-01-页-a-manimce.mp4").write_bytes(b"")
    ce, how = parity.resolve_twin(str(rtm))
    assert how == "suffix" and ce.endswith("01-页-01-页-a-manimce.mp4")


def test_fragment_under_page_dir_counts(tmp_path):
    """Rendered but never published to `ManimCE output/` -- still a twin."""
    assets = _tree(tmp_path)
    rtm = assets / "RTM output" / "01-页-a.mp4"
    rtm.write_bytes(b"")
    final = assets / "ManimCE code" / "final" / "01-页"
    final.mkdir(parents=True)
    (final / "01-页-a-manimce.mp4").write_bytes(b"")
    ce, how = parity.resolve_twin(str(rtm))
    assert how == "fragment" and ce.endswith("01-页-a-manimce.mp4")


def test_page_video_twin_under_its_own_dir(tmp_path):
    """A page whose whole clip is one scene renders into `final/<name>/`."""
    assets = _tree(tmp_path)
    rtm = assets / "RTM output" / "01-页.mp4"
    rtm.write_bytes(b"")
    final = assets / "ManimCE code" / "final" / "01-页"
    final.mkdir(parents=True)
    (final / "01-页-scene-manimce.mp4").write_bytes(b"")
    ce, how = parity.resolve_twin(str(rtm))
    assert how == "fragment" and ce.endswith("01-页-scene-manimce.mp4")


def test_missing_twin_is_reported(tmp_path):
    assets = _tree(tmp_path)
    rtm = assets / "RTM output" / "01-页-a.mp4"
    rtm.write_bytes(b"")
    assert parity.resolve_twin(str(rtm)) == (None, "none")


def test_unpaired_reason_names_the_cause(tmp_path):
    assets = _tree(tmp_path)
    legacy = assets / "RTM output" / "sample.mp4"
    legacy.write_bytes(b"")
    assert "legacy" in parity.unpaired_reason(str(legacy))

    stray = assets / "RTM output" / "other.mp4"
    stray.write_bytes(b"")
    assert "stray" in parity.unpaired_reason(str(stray))

    no_twin = assets / "RTM output" / "01-页-b.mp4"
    no_twin.write_bytes(b"")
    assert "no CE twin script" in parity.unpaired_reason(str(no_twin))

    (assets / "ManimCE code" / "01-页-manimce.py").write_text("", encoding="utf-8")
    assert "produced no file" in parity.unpaired_reason(str(no_twin))


def test_walk_only_looks_at_rtm_output(tmp_path):
    assets = _tree(tmp_path)
    (assets / "RTM output" / "01-页-a.mp4").write_bytes(b"")
    (assets / "RTM output" / "notes.txt").write_text("x", encoding="utf-8")
    rows = parity.walk("01-页", wiki=str(tmp_path))
    assert [os.path.basename(r[0]) for r in rows] == ["01-页-a.mp4"]


# -- measuring -------------------------------------------------------------

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None
                                or shutil.which("ffprobe") is None,
                                reason="needs ffmpeg + ffprobe")


def test_identical_clips_diff_to_zero(tmp_path):
    a = _clip(str(tmp_path / "a.mp4"))
    b = _clip(str(tmp_path / "b.mp4"))
    diff, na, nb = parity.diff_clip(a, b, (64, 36), 4.0)
    assert na == nb and len(diff) == na
    assert diff.max() == 0.0


def test_different_clips_diff_to_positive(tmp_path):
    a = _clip(str(tmp_path / "a.mp4"))
    b = str(tmp_path / "b.mp4")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi",
         "-i", "smptebars=size=64x36:rate=10:duration=1",
         "-pix_fmt", "yuv420p", "-y", b], check=True)
    diff, _na, _nb = parity.diff_clip(a, b, (64, 36), 4.0)
    assert diff.mean() > 1.0


def test_frame_count_mismatch_is_reported_not_hidden(tmp_path):
    short = _clip(str(tmp_path / "short.mp4"), seconds=1)
    long = _clip(str(tmp_path / "long.mp4"), seconds=2)
    diff, na, nb = parity.diff_clip(short, long, (64, 36), 4.0)
    assert (na, nb) == (10, 20)
    assert len(diff) == 10          # compared on the common prefix ...
    assert na != nb                 # ... and the caller can still see it
