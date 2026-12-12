# Test suite

Pytest tests for the renderer and for the ManimCE behaviour RTM patches. They exercise the real
Vulkan backend (headless where possible), so they are slower than unit tests and need a working
driver.

```bash
pip install -e ".[test]"     # manim + pytest, per pyproject's optional-dependencies
python -m pytest tests -q
python -m pytest tests -q -k "transform and not slow"
```

## Layout

- One file per area: shape/arc fill, arrows, gradient stops, transform/wait gaps, plot surfaces,
  timeline semantics, bundled-Manifest parity.
- `conftest.py` imports `real_time_manim` **before collection**. That is load-bearing: RTM installs
  its bundled ManimCE under `sys.modules["manim"]` only if the name is free, so a module that
  imports `manim` first would silently make the suite test an external copy. Do not remove it.
- Tests that need a real window skip themselves on machines without Vulkan (`window_available()` in
  `tools/rtm_verify.py`).

## TeX: what the LaTeX suites need

Thirteen modules build `Tex` / `MathTex` (or `LabeledDot`, `Brace`, `Matrix`..., which wrap one),
and manim's pipeline is `latex` -> `.dvi` -> `dvisvgm` -> `.svg`.  A machine with **no** TeX
skips them; a machine with a *partial* TeX must not fail them, so the gate is
`tests/_latex_ready.py`: it requires `latex`, `dvisvgm` **and** `standalone.cls` (manim's
template class) and the skip message names whichever is missing.  `shutil.which("latex")` alone
was not enough -- a minimal TeX Live ships the compiler without `standalone.cls`, which turned
53 skips into 49 failures inside `tex_file_writing`.

Verified composition (all of these compile the suite):

```bash
# minimal, ~200 MB
nix-shell -p 'with import <nixpkgs> {}; texlive.combine {
  inherit (texlive) scheme-small standalone dvisvgm preview; }'

# the older recipe, also fine
nix-shell -p 'with import <nixpkgs> {}; texlive.combine {
  inherit (texlive) scheme-medium standalone physics doublestroke calligra
                   wasysym ragged2e contour microtype preview; }'
```

On Debian/Ubuntu: `apt install texlive-latex-extra texlive-science dvisvgm` (`texlive-full` is
the safe overkill).

Three states, all measured on one machine:

| formula backend | result |
| --- | --- |
| none (no TeX, no `typst`) | **1263 passed / 144 skipped / 0 failed** |
| `pip install "real-time-manim[typst]"` | **1309 passed / 98 skipped / 0 failed** |
| Typst **and** TeX (the `nix-shell` recipe above) | **1392 passed / 15 skipped / 0 failed** |

With a TeX install, the 15 remaining skips are: 6 `play02_text_diff_verdict` cases that need the
wiki's sample videos, 1 Windows-only `user32` prototype test, 1 `run_all.py` batch script, and the
three opt-ins (`RTM_BASELINE`, `RTM_PERF`, the wiki-video pack).  Nothing is skipped for a missing
formula backend any more.

The Typst route is the no-TeX alternative, and it is not a full substitute: it covers only the
`MathTex` subset its converter recognises, so `Tex`, `Brace.get_text`, `Matrix`, `BulletedList` and
axis labels still need the LaTeX toolchain.  Those tests are guarded separately
(`test_typst_support.py::needs_latex`, `_formula_why()` in the dev-only graphics packs) so a Typst
install produces skips, never failures.

## Verifying `jobs=N` without a GPU

The suite cannot cover the parallel recorder end to end (CI has no Vulkan device and
the tests use stand-in DLLs), so its exactness is checked by hand:

```bash
# Encode losslessly, or the comparison measures the encoder instead of the
# renderer: the workers encode their segments separately and they are joined
# with `-c copy`, so a normal CRF encode reconstructs slightly differently at
# each segment's keyframe even when the rendered frames are identical.
python - <<'PY'
from real_time_manim import fast_record_scene
from my_scene import MyScene
for jobs in (None, 4):
    fast_record_scene(MyScene, "cmp_%s.mp4" % jobs, jobs=jobs, crf=0, overwrite=True)
PY
for j in None 4; do ffmpeg -loglevel error -i cmp_$j.mp4 -f framemd5 - | grep -v '^#' > cmp_$j.md5; done
diff cmp_None.md5 cmp_4.md5        # must be empty
```

`test_fast_forward.py::test_a_draw_false_replay_matches_the_drawn_walk` pins the
property underneath in pure Python: a frame-parallel worker replays the frames
before its window with `render_at(draw=False)`, which must leave exactly the
state the drawn walk leaves.

## What lives here

| path | what it is |
| --- | --- |
| `tests/test_*.py` | the regression suite (~1200 cases): timeline/animation, shapes/paint/3D, text/Typst/TeX, recording/encoding/parallel, scene/camera, compatibility |
| `tests/studio/` | **Test Studio**: a GUI that builds a *case pack* (JSON) and a headless runner that executes it (`run.py`); the user picks the scenes and the checks |
| `tests/parity/` | **RTM vs ManimCE frame metrics**: `missing` / `extra` / `ink` / `psnr` buckets with tolerances, unit-tested on synthetic frames |
| `tests/test_perf_budget.py` | **speed guards**, opt-in with `RTM_PERF=1` (they need a GPU): a per-scene frame-cost budget that catches catastrophic regressions |
| `tests/test_agent_docs.py` | **the agent entry points**: `llms-full.txt` is current (`scripts/make_llms_full.py --check`), every `RTM-Wiki/agent/*.md` is linked from `llms.txt`, links resolve, and the wheel's `build_py` hook really copies the docs into `real_time_manim/_agent/` |
| `scripts/bench/` | the **speed benchmark harness** behind the wiki table (`compare.py`, `best_of.py`, `scene_types_*`, `surface_*`); not part of pytest |

`tests/paint_order_probe.py` is a helper the paint-order tests share, not a suite.

## Dev-only tests

Seven files (`test_check_bindings`, `test_open_path_chord`, `test_phase1a_animations`,
`test_phase2_graphics`, `test_phase5_tools`, `test_phase7_remaining`, `test_wiki_render_publish`)
import helpers from the sibling `tools/` checkout, which is intentionally not in this repository.
They start with `pytest.importorskip("tools…")`, so a clean clone skips them instead of failing
collection. To run them, place the development `tools/` tree next to `tests/`.

## Packaging

`MANIFEST.in` prunes `tests/` from the sdist: these are repository tests, not something a
`pip install real-time-manim` user receives.
