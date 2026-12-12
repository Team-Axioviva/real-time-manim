# -*- coding: utf-8 -*-
"""Is the LaTeX toolchain usable *for manim*, not just present?

`shutil.which("latex") is None` was the gate in twelve test files, and it is
too weak: a minimal TeX Live (`scheme-small`) ships `latex` without
`standalone.cls`, which is the class manim's formula template uses.  The tests
then ran and failed inside `manim.utils.tex_file_writing` instead of skipping,
so a half-installed TeX produced 49 confusing failures.

manim's chain is `latex` (to `.dvi`) -> `dvisvgm` (to `.svg`), so all three
have to be there: the compiler, the converter, and the template class.
"""
import shutil
import subprocess


def _probe():
    if shutil.which("latex") is None:
        return False, "LaTeX is not installed"
    if shutil.which("dvisvgm") is None:
        return False, ("dvisvgm is not installed -- manim turns the .dvi into "
                       ".svg with it, so `latex` alone cannot render a formula")
    # manim's template needs both: `standalone.cls` to wrap the formula and
    # `preview.sty` for the dvisvgm round trip.  A TeX with the first but not
    # the second compiles the .tex and then fails on the .dvi, which is the
    # 49-failure mode this probe exists to stop.
    missing = []
    for cls in ("standalone.cls", "preview.sty"):
        try:
            found = subprocess.run(["kpsewhich", cls],
                                   capture_output=True, text=True, check=False)
        except OSError:
            return False, "kpsewhich is not installed"
        if not found.stdout.strip():
            missing.append(cls)
    if missing:
        return False, ("this TeX install has no %s (a minimal TeX Live does "
                       "not); install texlive-latex-extra, or use the Typst "
                       "path (`pip install real-time-manim[typst]`)"
                       % " / ".join(missing))
    return True, ""


LATEX_OK, LATEX_WHY = _probe()
