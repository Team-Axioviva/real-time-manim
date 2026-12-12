"""Frozen 1920x1080@60 byte baselines for the four bench scenes.

These are the exact md5s of ``scripts/bench/scene_types_rtm.py`` rendered with
``RTM_CRF=23`` on the Linux reference machine (ffmpeg x264 ``-preset fast``).
Every later output-format phase must leave them byte-identical; a change here
means 1080p60 regressed even if a new size looks fine.

They are checked by ``tests/test_output_baselines.py``.  The render is opt-in
(``RTM_BASELINE=1``) because it needs a GPU and four 4 s records; the constants
themselves are asserted on every run, so a typo cannot silently weaken the
gate.

Regenerate only when the *content* of a scene is intentionally changed, and say
so in the commit message.
"""

#: case name -> md5 of the encoded mp4.
BASELINE_MD5 = {
    "heavy": "79e2afba5322c89a0d87ab4b32a4b19b",
    "static": "ab60f62a80014f837b0925176c7c5e8b",
    "text": "36bb0f4a454481b8d9444a59fb1f871a",
    "vector": "69a4245d9e8bdfd36b847b40c02d0aa7",
}

#: The encode setting the baselines were produced with.
BASELINE_CRF = 23
#: The baseline format.
BASELINE_FORMAT = {"width": 1920, "height": 1080, "fps": 60}
