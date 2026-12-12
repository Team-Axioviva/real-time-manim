#!/usr/bin/env python3
"""Build ``llms-full.txt``: the whole agent wiki in one file.

`llms.txt` is the index an agent reads first; a tool that can only fetch or
paste **one** file should not have to walk seventeen.  This concatenates the
index with every `RTM-Wiki/agent/*.md`, in the read order the index gives.

    python scripts/make_llms_full.py           # write llms-full.txt
    python scripts/make_llms_full.py --check   # exit 1 if it is out of date

`--check` is what `tests/test_agent_docs.py` runs, so the full file cannot
drift from the sources it is built from.
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT = os.path.join(ROOT, "RTM-Wiki", "agent")
OUT = os.path.join(ROOT, "llms-full.txt")

#: Read order -- the same order `RTM-Wiki/agent/README.md` §8 recommends.
ORDER = (
    "README.md",
    "setup.md",
    "debug.md",
    "runtime.md",
    "scene-camera.md",
    "patterns.md",
    "gotchas.md",
    "mobject.md",
    "animation-transform.md",
    "animation-motion.md",
    "geometry.md",
    "text.md",
    "coords-charts.md",
    "three-d.md",
    "graph-vector.md",
    "utils.md",
    "filmcraft.md",
    "runbook.md",
    "style.md",
)


def _sections():
    """Every agent markdown file, in read order (unknown files last, sorted)."""
    present = [n for n in os.listdir(AGENT) if n.endswith(".md")]
    ordered = [n for n in ORDER if n in present]
    ordered += sorted(n for n in present if n not in ORDER)
    return ordered


def build() -> str:
    header = open(os.path.join(ROOT, "llms.txt"), encoding="utf-8").read().rstrip("\n")
    parts = [
        header,
        "",
        "---",
        "",
        "# Full agent reference",
        "",
        "Everything below is `RTM-Wiki/agent/`, concatenated in the suggested read order",
        "(``python scripts/make_llms_full.py`` regenerates this file; the agent-facing",
        "index above is `llms.txt`).",
    ]
    for name in _sections():
        body = open(os.path.join(AGENT, name), encoding="utf-8").read().rstrip("\n")
        parts += ["", "---", "",
                  "<!-- source: RTM-Wiki/agent/%s -->" % name, "", body]
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="do not write; exit 1 when llms-full.txt is stale")
    args = ap.parse_args(argv)

    text = build()
    if args.check:
        try:
            current = open(OUT, encoding="utf-8").read()
        except OSError:
            current = None
        if current != text:
            print("llms-full.txt is out of date -- run scripts/make_llms_full.py",
                  file=sys.stderr)
            return 1
        print("llms-full.txt is current (%d bytes)" % len(text))
        return 0

    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    print("wrote %s (%d bytes, %d sections)" % (OUT, len(text), len(_sections())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
