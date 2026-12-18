# -*- coding: utf-8 -*-
"""A remover on a nested submobject must remove it from the scene tree.

RTM's own ``FadeOut``/``Uncreate``/``Unwrite`` inherit
``real_time_manim.animations.base.Animation.clean_up_from_scene``.  Its old
guard only called ``scene.remove`` when the animated mobject was a top-level
root, so a remover aimed at a submobject left the parent group in the scene;
``FadeOut.finish`` then released the opacity channel and the faded object
popped back at full strength.  ManimCE calls ``scene.remove(mobject)``
unconditionally, and ``Scene.remove`` restructures the family (removing the
child, promoting or dissolving the parent).  The wiki sample
``03-动画/变换/04-位置互换与复制式变换`` hit this after ``Swap(a, b)``: the
Swap animation adds ``Group(a, b)``, then ``FadeOut(a)`` / ``FadeOut(b)`` left
the A/B labels visible for the rest of the clip.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import real_time_manim  # noqa: F401  (claims bundled manim)
from manim import Group, Scene, Text
from real_time_manim.animations.fade_out import FadeOut as RtmFadeOut


def _scene_with(mobject):
    scene = Scene.__new__(Scene)
    scene.mobjects = [mobject]
    scene.foreground_mobjects = []
    return scene


def test_fadeout_of_nested_text_removes_it_and_promotes_sibling():
    a = Text("A", font_size=40)
    b = Text("B", font_size=40)
    group = Group(a, b)
    scene = _scene_with(group)

    anim = RtmFadeOut(a)
    anim.clean_up_from_scene(scene)

    members = [m for root in scene.mobjects for m in root.get_family()]
    assert a not in members
    assert b in members
    assert group not in scene.mobjects, "empty parent group must dissolve"
    assert scene.mobjects == [b]


def test_fadeout_of_both_group_members_removes_the_group():
    a = Text("A", font_size=40)
    b = Text("B", font_size=40)
    group = Group(a, b)
    scene = _scene_with(group)

    for mob in (a, b):
        RtmFadeOut(mob).clean_up_from_scene(scene)

    assert scene.mobjects == []


def test_fadeout_of_top_level_group_still_removes_the_whole_group():
    a = Text("A", font_size=40)
    b = Text("B", font_size=40)
    group = Group(a, b)
    scene = _scene_with(group)

    RtmFadeOut(group).clean_up_from_scene(scene)

    assert scene.mobjects == []
