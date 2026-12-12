"""The agent-facing docs must be findable, and must not drift.

An agent that is handed the wheel, or that clones the repository, should reach
`llms.txt` without knowing a URL in advance.  These tests pin the three routes
(the index, the single-file concatenation, and the copy inside the package) and
the one rule that keeps them honest: `llms-full.txt` is generated from the
files it claims to contain, so a stale copy fails here rather than silently
serving an older wiki.
"""
import ast
import json
import os
import re
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT = os.path.join(REPO, "RTM-Wiki", "agent")
SETUP = os.path.join(AGENT, "setup.md")
DEBUG = os.path.join(AGENT, "debug.md")
LLMS = os.path.join(REPO, "llms.txt")
LLMS_FULL = os.path.join(REPO, "llms-full.txt")

#: Markdown links whose target is not a repository path.
_EXTERNAL = re.compile(r"^(?:[a-z]+:|#|mailto:)")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _links(text):
    return [t for t in re.findall(r"\]\(([^)\s]+)\)", text) if not _EXTERNAL.match(t)]


def test_llms_full_is_generated_from_the_wiki():
    """`llms-full.txt` is a build artefact: `--check` must pass."""
    proc = subprocess.run(
        [sys.executable, os.path.join(REPO, "scripts", "make_llms_full.py"), "--check"],
        cwd=REPO, capture_output=True, text=True,
    )
    assert proc.returncode == 0, (
        "llms-full.txt is stale -- run `python scripts/make_llms_full.py`\n"
        + proc.stdout + proc.stderr
    )


def test_llms_full_contains_every_agent_page():
    text = _read(LLMS_FULL)
    missing = [name for name in sorted(os.listdir(AGENT))
               if name.endswith(".md") and "<!-- source: RTM-Wiki/agent/%s -->" % name not in text]
    assert not missing, "not concatenated into llms-full.txt: %s" % ", ".join(missing)


def test_llms_index_points_at_every_agent_page():
    """The index is the entry point; nothing may be reachable only by browsing."""
    text = _read(LLMS)
    missing = [name for name in sorted(os.listdir(AGENT))
               if name.endswith(".md") and "RTM-Wiki/agent/%s" % name not in text]
    assert not missing, "not linked from llms.txt: %s" % ", ".join(missing)


def test_llms_links_resolve():
    """Every repository-relative link in the agent entry points is a real path."""
    broken = []
    for doc in (LLMS, os.path.join(AGENT, "README.md")):
        base = os.path.dirname(doc)
        for target in _links(_read(doc)):
            path = os.path.normpath(os.path.join(base, target.split("#")[0]))
            if not os.path.exists(path):
                broken.append("%s -> %s" % (os.path.relpath(doc, REPO), target))
    assert not broken, "broken links:\n" + "\n".join(broken)


def test_agent_docs_reachable_from_the_package(tmp_path):
    """`import real_time_manim` alone must lead to the reference in a source tree.

    Runs in a subprocess: the package lazily binds `real_time_manim.record`,
    `.window`, ... on first attribute access, so importing it here and dropping
    it from ``sys.modules`` again leaves the rest of the suite with a
    half-initialised package.
    """
    code = (
        "import json, os\n"
        "import real_time_manim as rtm\n"
        "docs = rtm.agent_docs()\n"
        "index = rtm.llms()\n"
        "full = rtm.llms(full=True)\n"
        "print(json.dumps({\n"
        "    'docs': docs,\n"
        "    'has_readme': bool(docs) and (\n"
        "        os.path.exists(os.path.join(docs, 'README.md'))\n"
        "        or os.path.exists(os.path.join(docs, 'RTM-Wiki', 'agent', 'README.md'))),\n"
        "    'first_line': index.splitlines()[0],\n"
        "    'longer': len(full) > len(index),\n"
        "    'runbook': '<!-- source: RTM-Wiki/agent/runbook.md -->' in full,\n"
        "}))\n"
    )
    env = dict(os.environ, PYTHONPATH=REPO)
    proc = subprocess.run([sys.executable, "-c", code], cwd=str(tmp_path),
                          env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    seen = json.loads(proc.stdout.strip().splitlines()[-1])
    assert seen["docs"] and os.path.isdir(seen["docs"])
    assert seen["has_readme"]
    assert seen["first_line"] == "# Real-Time Manim (RTM)"
    assert seen["longer"] and seen["runbook"]


def test_wheel_build_hook_lists_every_agent_doc():
    """`_AGENT_DOCS` and the `build_py` hook, read straight from the AST.

    This half runs everywhere; the end-to-end copy below needs a build
    environment (setuptools + wheel) and skips without one.
    """
    tree = ast.parse(_read(os.path.join(REPO, "setup.py")))
    cls = next(n for n in tree.body
               if isinstance(n, ast.ClassDef) and n.name == "PlatformBuildPy")
    names = next(n for n in cls.body
                 if isinstance(n, ast.Assign)
                 and any(getattr(t, "id", None) == "_AGENT_DOCS" for t in n.targets))
    shipped = ast.literal_eval(names.value)
    for required in ("llms.txt", "llms-full.txt", "AGENTS.md"):
        assert required in shipped, "%s is not copied into the wheel" % required
    methods = {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
    assert "_copy_agent_docs" in methods
    run = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "run")
    assert "_copy_agent_docs" in ast.unparse(run)


def test_wheel_build_copies_agent_docs(tmp_path):
    """The wheel's build hook really copies the docs into `real_time_manim/_agent/`."""
    pytest.importorskip("setuptools")
    out = tmp_path / "names.json"
    code = (
        "import json, runpy, sys, os, types\n"
        "try:\n"
        "    import wheel.bdist_wheel\n"
        "except ImportError:  # `wheel` is a build requirement, not a test one\n"
        "    pkg, mod = types.ModuleType('wheel'), types.ModuleType('wheel.bdist_wheel')\n"
        "    mod.bdist_wheel = type('bdist_wheel', (), {})\n"
        "    pkg.bdist_wheel = mod\n"
        "    sys.modules['wheel'], sys.modules['wheel.bdist_wheel'] = pkg, mod\n"
        "import setuptools\n"
        "from setuptools.dist import Distribution\n"
        "setuptools.setup = lambda **kw: None\n"
        "ns = runpy.run_path(%r, run_name='setup')\n"
        "cmd = ns['PlatformBuildPy'](Distribution())\n"
        "cmd.build_lib = %r\n"
        "cmd._copy_agent_docs()\n"
        "dest = os.path.join(%r, 'real_time_manim', '_agent')\n"
        "json.dump(sorted(os.listdir(dest)), open(%r, 'w'))\n"
    ) % (os.path.join(REPO, "setup.py"), str(tmp_path), str(tmp_path), str(out))
    proc = subprocess.run([sys.executable, "-c", code], cwd=REPO,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    names = json.loads(out.read_text())
    for required in ("llms.txt", "llms-full.txt", "AGENTS.md", "README.md"):
        assert required in names, "%s is not copied into the wheel" % required
    agent_pages = {n for n in os.listdir(AGENT) if n.endswith(".md")}
    assert agent_pages <= set(names), "missing from the wheel: %s" % (agent_pages - set(names))


def test_module_entry_point_prints_the_docs(tmp_path):
    """`python -m real_time_manim` is the route with no clone and no URL."""
    env = dict(os.environ, PYTHONPATH=REPO)
    run = lambda *a: subprocess.run([sys.executable, "-m", "real_time_manim", *a],
                                    cwd=str(tmp_path), env=env,
                                    capture_output=True, text=True)
    path = run("--path")
    assert path.returncode == 0, path.stderr
    assert os.path.exists(os.path.join(path.stdout.strip(), "llms.txt"))
    index = run()
    assert index.stdout.startswith("# Real-Time Manim (RTM)")
    full = run("--full")
    assert len(full.stdout) > len(index.stdout)


def test_sdist_lists_the_agent_docs():
    manifest = _read(os.path.join(REPO, "MANIFEST.in"))
    for entry in ("include llms.txt", "include llms-full.txt", "include AGENTS.md",
                  "recursive-include RTM-Wiki/agent *.md"):
        assert entry in manifest


def test_setup_py_parses():
    ast.parse(_read(os.path.join(REPO, "setup.py")))


def _python_blocks(path):
    return re.findall(r"```python\n(.*?)```", _read(path), re.S)


def test_setup_snippets_compile():
    """Every Python block in the setup page is real code, not pseudocode."""
    blocks = _python_blocks(SETUP)
    assert len(blocks) >= 2, "setup.md lost its triage / probe snippets"
    for index, block in enumerate(blocks):
        compile(block, "setup.md block %d" % index, "exec")


def test_setup_triage_runs(tmp_path):
    """The triage block an agent is told to run first must actually run."""
    triage = _python_blocks(SETUP)[0]
    env = dict(os.environ, PYTHONPATH=REPO)
    proc = subprocess.run([sys.executable, "-c", triage], cwd=str(tmp_path),
                          env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for label in ("package", "native lib", "display", "ffmpeg"):
        assert label in proc.stdout, "triage printed no %r line" % label

def test_debug_snippets_compile():
    """Every Python block in the debugging page is real code."""
    blocks = _python_blocks(DEBUG)
    assert len(blocks) >= 3, "debug.md lost its stills / slider / parity snippets"
    for index, block in enumerate(blocks):
        compile(block, "debug.md block %d" % index, "exec")


def test_debug_page_names_the_public_api():
    """The names the page tells an agent to call must exist on the package."""
    import real_time_manim as rtm

    for name in ("FrameServer", "FramePreview", "contact_sheet"):
        assert hasattr(rtm, name), "debug.md names real_time_manim.%s" % name
    for method in ("save_frame", "save_frame_async", "export_frames", "frame_times",
                   "flush", "close"):
        assert hasattr(rtm.FrameServer, method), "FrameServer.%s" % method
    for method in ("run", "close", "time_of", "frame_of"):
        assert hasattr(rtm.FramePreview, method), "FramePreview.%s" % method
