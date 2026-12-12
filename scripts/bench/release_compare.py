"""Six-way speed comparison: this RTM, the previous RTM, and ManimCE.

    python scripts/bench/release_compare.py --old-dir /tmp/rtm-old

Columns, for each of the wiki's scene rows (vector / heavy / text / static):

* **RTM now, default** -- ``fast_record_scene`` as shipped (crf 18, preset fast,
  ``jobs=None``).
* **RTM now, best** -- the fastest of the knobs the recorder exposes at that same
  quality: ``jobs`` in {none, 4} x ``preset`` in {fast, veryfast}.
* **RTM old, default / best** -- the same two, run from ``--old-dir`` (a
  worktree of the commit before the optimisation round).  Its native library
  must already be built there.
* **ManimCE, default / best** -- ``manim`` as installed, and the fastest of
  ``max_inflight_encoders`` in {1, 4}.  CE pins crf 23 and has no other knob, so
  the RTM side is also run at crf 23 for the *best* column only when the user
  asks for it (``--crf 23``); the default column always uses RTM's own default.

Every configuration is run ``--repeats`` times and the minimum wall time is
kept: on a laptop the clock drifts and "best" means best.

``--size WxH`` / ``--fps N`` forward the output format to the RTM scene scripts
(``scene_types_rtm.py`` grew those flags with the output-format work).  ManimCE
has no equivalent in ``scene_types_ce.py``, so a non-default format compares
RTM at that format against CE at CE's own default -- read those two columns as
two separate measurements, not one ratio.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
LINE = re.compile(r"^\[(ce|rtm)\]\s+(\S+)\s+([0-9.]+) s")

SCENES = ("vector", "heavy", "text", "static")

RTM_CONFIGS = (
    ("default", {}),
    ("jobs=4", {"RTM_JOBS": "4"}),
    ("veryfast", {"RTM_PRESET": "veryfast"}),
    ("jobs=4+veryfast", {"RTM_JOBS": "4", "RTM_PRESET": "veryfast"}),
)
CE_CONFIGS = (
    ("default", {}),
    ("inflight=1", {"CE_INFLIGHT": "1"}),
    ("inflight=4", {"CE_INFLIGHT": "4"}),
)


def run_one(script_dir, script, scene, env_extra, seconds, repeats,
            extra_args=()):
    best = float("inf")
    for _ in range(repeats):
        env = dict(os.environ)
        env["BENCH_SECONDS"] = str(seconds)
        env.update(env_extra)
        # Each side must see its own tree: the scene modules live next to the
        # engine, and the old tree's package must not be shadowed.
        env["PYTHONPATH"] = os.pathsep.join(
            [script_dir, ROOT] + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p])
        lib = os.path.join(os.path.dirname(script_dir), "dist", "release")
        env["LD_LIBRARY_PATH"] = lib + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        env["DYLD_LIBRARY_PATH"] = lib + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
        cmd = [sys.executable, os.path.join(script_dir, script), scene]
        cmd.extend(extra_args)
        proc = subprocess.run(cmd, cwd=script_dir, env=env, capture_output=True,
                              text=True)
        found = None
        for line in proc.stdout.splitlines():
            match = LINE.match(line.strip())
            if match:
                found = float(match.group(3))
                break
        if found is None:
            raise RuntimeError("%s %s failed:\n%s\n%s"
                               % (script, scene, proc.stdout[-600:],
                                  proc.stderr[-600:]))
        best = min(best, found)
    return best


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old-dir", required=True,
                    help="worktree of the previous RTM (its dist/release must be built)")
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--scenes", nargs="*", default=list(SCENES))
    ap.add_argument("--size", default="1920x1080",
                    help="RTM output size WxH (default 1920x1080)")
    ap.add_argument("--fps", type=int, default=60,
                    help="RTM output frame rate (default 60)")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    rtm_args = []
    if args.size != "1920x1080":
        rtm_args += ["--size", args.size]
    if args.fps != 60:
        rtm_args += ["--fps", str(args.fps)]

    new_dir = HERE
    old_dir = os.path.join(os.path.abspath(args.old_dir), "scripts", "bench")
    if not os.path.isdir(old_dir):
        raise SystemExit("no scripts/bench under %s" % args.old_dir)

    results = {}
    for scene in args.scenes:
        row = {}
        for label, extra in RTM_CONFIGS:
            row["now " + label] = run_one(new_dir, "scene_types_rtm.py", scene,
                                          extra, args.seconds, args.repeats,
                                          rtm_args)
            row["old " + label] = run_one(old_dir, "scene_types_rtm.py", scene,
                                          extra, args.seconds, args.repeats,
                                          rtm_args)
        for label, extra in CE_CONFIGS:
            row["ce " + label] = run_one(new_dir, "scene_types_ce.py", scene,
                                         extra, args.seconds, args.repeats)
        results[scene] = row
        print("[cmp] %-7s %s" % (scene, {k: round(v, 2) for k, v in row.items()}),
              flush=True)

    def best(prefix):
        return min((row[prefix + label] for label in
                    [c[0] for c in RTM_CONFIGS] + [c[0] for c in CE_CONFIGS]
                    if prefix + label in row))

    print("\n| scene | RTM now best | RTM old best | RTM now default | RTM old default "
          "| CE best | CE default |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for scene in args.scenes:
        row = results[scene]
        print("| %s | %.2f | %.2f | %.2f | %.2f | %.2f | %.2f |"
              % (scene,
                 min(row["now " + l] for l, _ in RTM_CONFIGS),
                 min(row["old " + l] for l, _ in RTM_CONFIGS),
                 row["now default"], row["old default"],
                 min(row["ce " + l] for l, _ in CE_CONFIGS), row["ce default"]))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2)
            fh.write("\n")
        print("\n[cmp] raw numbers in %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
