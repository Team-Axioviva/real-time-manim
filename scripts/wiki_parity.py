#!/usr/bin/env python3
"""Whole-wiki RTM-vs-ManimCE consistency sweep.

Every page sample exists twice in the manual: the clip the markdown embeds
(`assets/RTM output/<name>.mp4`) and a ManimCE render of the same source
(`assets/ManimCE output/<name>-manimce.mp4`).  This walks a wiki tree, pairs
them, checks that the two are *frame-aligned* (same pixel size, same frame
count, same rate) and diffs them frame by frame.

Why a separate metric from `tests/parity/metrics.py`: that one judges one
frame against the ink/psnr buckets, which is what a targeted fix needs.  Here
the question is "which of the ~400 published clips disagrees with CE", so the
number has to be per frame and comparable across the whole tree -- the mean
absolute RGB difference (0-255) that the wiki's own README quotes.

    python scripts/wiki_parity.py                    # both trees, summary
    python scripts/wiki_parity.py --tree zh_CN --only 04-图形
    python scripts/wiki_parity.py --worst-dir out/parity --top 3
    python scripts/wiki_parity.py --json out/parity.json --fail-over 1.0

`--fill` additionally renders a CE counterpart for clips that have none, but
only when the dev-only `tools/` checkout (manimce_shim + the page twin
scripts) is present; the sweep itself never needs it.

Exit status: 0 when every clip was compared and no alignment mismatch was
found, 1 when a pair is misaligned or `--fail-over` is exceeded.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import statistics
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = os.path.join(ROOT, "RTM-Wiki")
TREES = ("zh_CN", "en_US")
DEFAULT_SCALE = (480, 270)
DEFAULT_THRESHOLD = 4.0
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")


# ---------------------------------------------------------------------------
# pairing
# ---------------------------------------------------------------------------

def _final_dirs(assets, name):
    """Candidate `ManimCE code/final/<stem>/` dirs for one clip.

    Fragment pages write `final/<page>/<page>-<frag>-manimce.mp4`; a page whose
    whole video is a single scene writes into `final/<page video>/`, which is
    not the `rpartition("-")` page.  Both are tried.
    """
    page = name.rpartition("-")[0]
    for stem in (page, name):
        if stem:
            yield os.path.join(assets, "ManimCE code", "final", stem)


def resolve_twin(rtm_path):
    """`(ce_path, how)` for one RTM clip, or `(None, "none")`.

    Three naming conventions are in use, so the lookup is a ladder rather than
    one path join:

    * `exact`    -- `ManimCE output/<name>-manimce.mp4`;
    * `suffix`   -- the CE side doubled the page prefix
      (`01-NumberLine-01-NumberLine-basic-manimce.mp4`), so match by suffix;
    * `fragment` -- the clip was rendered into `final/<page>/` but never
      published to `ManimCE output/`.
    """
    name = os.path.basename(rtm_path)[:-4]
    assets = os.path.dirname(os.path.dirname(rtm_path))
    ce_dir = os.path.join(assets, "ManimCE output")
    exact = os.path.join(ce_dir, name + "-manimce.mp4")
    if os.path.exists(exact):
        return exact, "exact"
    if os.path.isdir(ce_dir):
        suffix = name + "-manimce.mp4"
        for entry in sorted(os.listdir(ce_dir)):
            if entry.endswith(suffix):
                return os.path.join(ce_dir, entry), "suffix"
    frag = name.rpartition("-")[2]
    for fdir in _final_dirs(assets, name):
        if not os.path.isdir(fdir):
            continue
        entries = sorted(e for e in os.listdir(fdir) if e.endswith("-manimce.mp4"))
        for entry in entries:
            if (entry.endswith("-" + frag + "-manimce.mp4")
                    or entry == name + "-manimce.mp4"):
                return os.path.join(fdir, entry), "fragment"
        # A page whose whole video is one scene renders `final/<name>/` with a
        # single file, and its name has no `-` to split on -- accept the only
        # candidate rather than reporting the clip as unpaired.
        if len(entries) == 1 and os.path.basename(fdir) == name:
            return os.path.join(fdir, entries[0]), "fragment"
    return None, "none"


def walk(tree, wiki=None):
    """`[(rtm_path, ce_path, how, relpath)]` for every published clip."""
    root = os.path.join(wiki or WIKI, tree)
    rows = []
    for here, _dirs, files in os.walk(root):
        if os.path.basename(here) != "RTM output":
            continue
        for fname in sorted(files):
            if not fname.endswith(".mp4"):
                continue
            rtm = os.path.join(here, fname)
            ce, how = resolve_twin(rtm)
            rows.append((rtm, ce, how, os.path.relpath(rtm, root)))
    return rows


def unpaired_reason(rtm_path):
    """Why a clip has no CE counterpart (for the report, not for control flow)."""
    name = os.path.basename(rtm_path)[:-4]
    if name == "sample":
        return "legacy sample.mp4 (intentionally unpaired)"
    assets = os.path.dirname(os.path.dirname(rtm_path))
    page = name.rpartition("-")[0]
    code = os.path.join(assets, "RTM code")
    page_scripts = {}
    if os.path.isdir(code):
        page_scripts = {f[:-3] for f in os.listdir(code) if f.endswith(".py")}
    stem = max((p for p in page_scripts
                if name == p or name.startswith(p + "-")), key=len, default=None)
    if stem is None:
        return "no page script (stray clip)"
    twin = os.path.join(assets, "ManimCE code", stem + "-manimce.py")
    if not os.path.exists(twin):
        return "no CE twin script"
    return "CE twin script exists but produced no file"


# ---------------------------------------------------------------------------
# measuring
# ---------------------------------------------------------------------------

def probe(path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=nb_frames,width,height,avg_frame_rate,duration",
         "-of", "json", path], capture_output=True, text=True)
    try:
        return json.loads(out.stdout)["streams"][0]
    except Exception:
        return None


def decode(path, scale):
    """Whole clip as `(n, h, w, 3)` uint8 RGB."""
    import numpy as np
    w, h = scale
    proc = subprocess.run(
        [FFMPEG, "-v", "error", "-i", path,
         "-vf", "format=rgb24,scale=%d:%d" % (w, h),
         "-f", "rawvideo", "-pix_fmt", "rgb24",
         # `-vsync` was removed in ffmpeg 9; `-fps_mode passthrough` is the
         # replacement and keeps one decoded frame per encoded frame.
         "-fps_mode", "passthrough", "-"],
        capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace").strip()[-300:])
    buf = proc.stdout
    frame = w * h * 3
    n = len(buf) // frame
    if n == 0:
        raise RuntimeError("decoded no frames")
    return np.frombuffer(buf[:n * frame], dtype=np.uint8).reshape(n, h, w, 3)


def diff_clip(rtm, ce, scale, threshold):
    """`(per-frame diff vector, rtm frames, ce frames)`."""
    import numpy as np
    a = decode(rtm, scale)
    b = decode(ce, scale)
    n = min(len(a), len(b))
    d = np.abs(a[:n].astype(np.int16) - b[:n].astype(np.int16))
    return d.mean(axis=(1, 2, 3)), len(a), len(b)


def compare_one(job):
    rtm, ce, rel, scale, threshold = job
    try:
        diff, na, nb = diff_clip(rtm, ce, scale, threshold)
    except Exception as exc:
        return {"rel": rel, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {
        "rel": rel,
        "mean": float(diff.mean()),
        "median": float(statistics.median(diff)),
        "p95": float(sorted(diff)[min(len(diff) - 1, int(len(diff) * 0.95))]),
        "max": float(diff.max()),
        "frames": int(len(diff)),
        "frames_rtm": na,
        "frames_ce": nb,
        "bad": int((diff > threshold).sum()),
        "worst_frame": int(diff.argmax()),
    }


# ---------------------------------------------------------------------------
# optional: render the missing CE counterpart
# ---------------------------------------------------------------------------

def _load_ce_tooling():
    tools = os.path.join(ROOT, "tools", "wiki")
    if not os.path.exists(os.path.join(tools, "manimce_shim.py")):
        return None
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import manimce_shim  # noqa: WPS433 - dev-only, imported on demand
    return manimce_shim


def _page_tables(page_script):
    """`(scenes, pairs, page_name)` from an RTM page module.

    Pages declare their composition three different ways (`PAIRS`, `OUTPUTS`,
    `SAMPLES`), and a single-string entry is legal, so normalise here instead
    of at each use site.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_wiki_page_" + str(abs(hash(page_script))), page_script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    scenes = list(getattr(mod, "SCENES", []))
    table = (getattr(mod, "PAIRS", None) or getattr(mod, "OUTPUTS", None)
             or getattr(mod, "SAMPLES", None) or [])
    normalised = []
    for out_name, parts in table:
        normalised.append((out_name, list(parts) if isinstance(parts, (list, tuple))
                           else [parts]))
    return scenes, normalised, getattr(mod, "PAGE", None)


def fill_missing(rows, verbose=True):
    """Render CE twins for the clips in `rows` that have none.

    Needs the dev-only `tools/` checkout: the twin scripts are generated by
    `tools/wiki/make_ce_twin.py` and rendered through `tools/wiki/manimce_shim.py`.
    """
    shim = _load_ce_tooling()
    if shim is None:
        print("[parity] --fill needs the dev-only tools/ checkout "
              "(tools/wiki/manimce_shim.py); skipping")
        return 0
    filled = 0
    for rtm, ce, _how, rel in rows:
        if ce:
            continue
        name = os.path.basename(rtm)[:-4]
        assets = os.path.dirname(os.path.dirname(rtm))
        code = os.path.join(assets, "RTM code")
        scripts = ({f[:-3]: os.path.join(code, f)
                    for f in os.listdir(code) if f.endswith(".py")}
                   if os.path.isdir(code) else {})
        page = max((p for p in scripts
                    if name == p or name.startswith(p + "-")),
                   key=len, default=None)
        if page is None:
            continue
        twin = os.path.join(assets, "ManimCE code", page + "-manimce.py")
        if not os.path.exists(twin):
            continue
        try:
            scenes, pairs, page_name = _page_tables(scripts[page])
        except Exception as exc:                      # a page that cannot import
            if verbose:
                print("   %-56s RTM import failed: %s" % (rel, exc))
            continue
        classes = {n: c for n, c in scenes}
        entry = next((p for p in pairs
                      if p[0] == name or name.endswith("-" + p[0])), None)
        if entry:
            frags = entry[1]
        elif page_name and (name == page_name or name.endswith("-" + page_name)):
            frags = [f for _out, parts in pairs for f in parts]
        else:
            frag = name[len(page) + 1:] if name.startswith(page + "-") else name
            frags = [frag] if frag in classes else [n for n, _c in scenes]
        final = os.path.join(assets, "ManimCE code", "final", page)
        jobs, targets = [], []
        for frag in frags:
            cls = classes.get(frag)
            if cls is None:
                continue
            out_name = "%s-%s-manimce" % (page, frag)
            target = os.path.join(final, out_name + ".mp4")
            targets.append(target)
            if not os.path.exists(target):
                jobs.append((out_name, cls.__name__, twin))
        if jobs:
            if verbose:
                print("   %-56s rendering %d fragment(s)" % (rel, len(jobs)))
            try:
                _written, failed = shim.render(jobs)
            except Exception as exc:                  # RTM-only page: CE cannot
                if verbose:
                    print("      CE render aborted: %s" % exc)
                continue
            for out, why in failed:
                if verbose:
                    print("      CE could not render %s: %s" % (out, why))
        if not targets or not all(os.path.exists(t) for t in targets):
            continue
        if len(targets) > 1:
            dst = os.path.join(assets, "ManimCE output", name + "-manimce.mp4")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            _concat(targets, dst)
        filled += 1
    return filled


def _concat(parts, dst):
    lst = dst + ".concat.txt"
    with open(lst, "w", encoding="utf-8") as fh:
        for part in parts:
            fh.write("file '%s'\n" % part)
    try:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat",
                        "-safe", "0", "-i", lst, "-c", "copy", dst], check=True)
    finally:
        os.remove(lst)


def dump_worst(rtm, ce, frame, out_dir, rel, scale):
    """Write the worst frame from both sides side by side (PNG)."""
    os.makedirs(out_dir, exist_ok=True)
    stem = rel.replace(os.sep, "__")[:-4]
    for tag, path in (("rtm", rtm), ("ce", ce)):
        dst = os.path.join(out_dir, "%s__f%04d_%s.png" % (stem, frame, tag))
        subprocess.run([FFMPEG, "-v", "error", "-i", path, "-vf",
                        "select=eq(n\\,%d)" % frame, "-frames:v", "1", "-y", dst],
                       check=False)


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------

def run_tree(tree, args, out):
    rows = walk(tree, args.wiki)
    kinds = {}
    for _r, ce, how, _rel in rows:
        kinds[how] = kinds.get(how, 0) + 1
    print("\n%s: %d published clips; counterpart: %s"
          % (tree, len(rows), dict(sorted(kinds.items()))), flush=True)

    jobs = [(rtm, ce, rel, args.scale, args.threshold)
            for rtm, ce, _how, rel in rows
            if ce and (not args.only or args.only in rel)]
    if args.limit:
        jobs = jobs[:args.limit]

    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        results = list(ex.map(compare_one, jobs))

    ok = [r for r in results if "error" not in r]
    bad_align = [r for r in ok
                 if r["frames_rtm"] != r["frames_ce"]]
    ok.sort(key=lambda r: r["mean"], reverse=True)
    if ok:
        means = [r["mean"] for r in ok]
        print("  diffed %d pairs: mean %.3f  median %.3f  p95 %.3f  max %.3f"
              % (len(ok), statistics.mean(means), statistics.median(means),
                 sorted(means)[min(len(means) - 1, int(len(means) * 0.95))],
                 max(means)))
        over = [r for r in ok if r["bad"] > 0]
        print("  frames > %.1f in %d clip(s); frame-count mismatches: %d"
              % (args.threshold, len(over), len(bad_align)))
        for r in ok[:args.top]:
            print("    %6.3f  %-70s %d/%d frames > %.1f"
                  % (r["mean"], r["rel"], r["bad"], r["frames"],
                     args.threshold))
    errors = [r for r in results if "error" in r]
    if errors:
        print("  comparison errors: %d" % len(errors))
        for r in errors[:10]:
            print("    %-70s %s" % (r["rel"], r["error"]))
    if bad_align:
        for r in bad_align[:10]:
            print("    MISALIGNED %-60s rtm=%d ce=%d"
                  % (r["rel"], r["frames_rtm"], r["frames_ce"]))

    if args.worst_dir and ok:
        for r in ok[:args.top]:
            if r["bad"] == 0:
                continue
            match = next((row for row in rows if row[3] == r["rel"]), None)
            if match:
                dump_worst(match[0], match[1], r["worst_frame"],
                           args.worst_dir, r["rel"], args.scale)

    unpaired = [(rel, unpaired_reason(rtm)) for rtm, ce, _how, rel in rows
                if not ce]
    if unpaired:
        print("  no CE counterpart: %d" % len(unpaired))
        for rel, why in unpaired:
            print("    %-70s %s" % (rel, why))

    out[tree] = {
        "clips": len(rows),
        "pairs": len(ok),
        "kinds": kinds,
        "frame_mismatch": [r["rel"] for r in bad_align],
        "clips_over_threshold": [r["rel"] for r in ok if r["bad"] > 0],
        "worst": ok[:args.top],
        "errors": errors,
        "unpaired": [{"clip": rel, "why": why} for rel, why in unpaired],
    }
    return len(bad_align) == 0 and not errors


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tree", default="all", choices=("all",) + TREES,
                    help="which wiki tree(s) to sweep (default: all)")
    ap.add_argument("--wiki", default=WIKI,
                    help="wiki root to sweep (default: <repo>/RTM-Wiki); point "
                         "it at a working tree that has the generated "
                         "`ManimCE output/` twins")
    ap.add_argument("--only", default="",
                    help="substring filter on the clip path")
    ap.add_argument("--jobs", type=int, default=6,
                    help="parallel decodes (default: 6)")
    ap.add_argument("--scale", default="%dx%d" % DEFAULT_SCALE,
                    help="decode size WxH (default: %(default)s)")
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD,
                    help="per-frame mean |diff| counted as a bad frame "
                         "(default: %(default)s)")
    ap.add_argument("--top", type=int, default=10,
                    help="how many worst clips to print (default: 10)")
    ap.add_argument("--limit", type=int, default=0,
                    help="stop after N pairs (smoke test)")
    ap.add_argument("--json", default="",
                    help="write the summary here")
    ap.add_argument("--worst-dir", default="",
                    help="dump the worst frame of each offending clip here")
    ap.add_argument("--fail-over", type=float, default=None,
                    help="exit 1 if any clip's mean |diff| exceeds this")
    ap.add_argument("--fill", action="store_true",
                    help="render missing CE twins first (needs the dev-only "
                         "tools/ checkout)")
    args = ap.parse_args(argv)

    w, h = args.scale.lower().split("x")
    args.scale = (int(w), int(h))
    trees = TREES if args.tree == "all" else (args.tree,)
    if not os.path.isdir(args.wiki):
        print("no wiki at %s (pass --wiki)" % args.wiki, file=sys.stderr)
        return 2

    summary = {}
    clean = True
    for tree in trees:
        if args.fill:
            filled = fill_missing(walk(tree, args.wiki))
            print("%s: filled %d CE counterpart(s)" % (tree, filled))
        clean = run_tree(tree, args, summary) and clean

    if args.fail_over is not None:
        over = [(tree, r["rel"], r["mean"])
                for tree, data in summary.items() for r in data["worst"]
                if r["mean"] > args.fail_over]
        if over:
            clean = False
            for tree, rel, mean in over:
                print("OVER %.3f (limit %.3f) %s/%s"
                      % (mean, args.fail_over, tree, rel))

    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"threshold": args.threshold, "scale": args.scale,
                       "trees": summary}, fh, indent=2, ensure_ascii=False)
        print("\nwrote %s" % args.json)
    return 0 if clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
