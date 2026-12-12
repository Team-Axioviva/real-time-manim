"""``python -m real_time_manim`` -- print the agent-facing reference.

An agent that has the wheel installed but no repository clone, no network and
no URL in its prompt should still be able to reach the docs.  The three routes
are deliberately redundant:

    python -m real_time_manim          # the index (llms.txt)
    python -m real_time_manim --full   # the whole agent wiki, concatenated
    python -m real_time_manim --path   # the directory holding them

Nothing here is imported at package-import time, so the library stays quiet.
"""
import sys

from . import agent_docs, llms


def main(argv=None):
    args = list(argv if argv is not None else sys.argv[1:])

    if "--help" in args or "-h" in args:
        print(__doc__.split("\n\n")[1])
        print("\n  python -m real_time_manim          index (llms.txt)")
        print("  python -m real_time_manim --full   whole agent wiki (llms-full.txt)")
        print("  python -m real_time_manim --path   directory holding them")
        return 0

    if "--path" in args:
        path = agent_docs()
        print(path or "agent docs are not installed with this package")
        return 0 if path else 1

    sys.stdout.write(llms(full="--full" in args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
