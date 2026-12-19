# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""The 3D view of RobotIK from Python: pictures without a screen (rk.Offscreen) of a robot, a mission and the
learning environments. Skipped without the view part of RobotIK or without an OpenGL context (EGL). The window
(rk.Viewer) needs a screen: it is not tested here."""

import pytest

import pyrobotik as rk
from pyrobotik import _native

np = pytest.importorskip("numpy")

#: The colour behind the scene of RobotIK (RenderedScene::BACKGROUND), in bytes.
BACKGROUND = np.array([31, 36, 46])


def _view_built() -> bool:
    if not _native.available():
        return False
    build = _native.build_folder()
    return build is not None and (build / "lib" / "librobotik-viewer-c.so").exists()


pytestmark = pytest.mark.skipif(not _view_built(), reason="the view part of RobotIK is not built")


def drawn(picture) -> int:
    """How many pixels are not the background."""
    return int((np.abs(picture.astype(int) - BACKGROUND).max(axis=2) > 3).sum())


@pytest.fixture
def offscreen():
    try:
        view = rk.Offscreen()
    except rk.RobotikError as error:
        pytest.skip(f"no OpenGL context without a window: {error}")
    yield view
    view.close()


def test_a_robot_gives_pictures_of_itself(offscreen):
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=offscreen) as robot:
        robot.run(0.2)
        picture = robot.picture(320, 240)
    assert picture.shape == (240, 320, 3)
    assert picture.dtype == np.uint8
    assert drawn(picture) > 320 * 240 // 20


def test_a_view_does_not_change_the_run(offscreen, plugins):
    scenario = plugins / "PickAndPlace" / "scenarios" / "pick_and_place.scenario.yaml"
    with rk.Mission.load(scenario) as headless:
        alone = headless.run()
    with rk.Mission.load(scenario, view=offscreen) as watched:
        seen = watched.run()
        assert drawn(watched.picture(160, 120)) > 160 * 120 // 20
    assert seen.passed == alone.passed
    assert seen.time == pytest.approx(alone.time)


def test_run_draws_its_view_during_the_run(offscreen, plugins):
    drawn = []
    offscreen._follow = drawn.append
    result = rk.run(plugins / "HelloWorld/scenarios/reach.scenario.yaml", seed=3, view=offscreen)
    assert result.passed and drawn and drawn[-1] > drawn[0]
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=offscreen) as robot:
        assert robot.picture(32, 24).shape == (24, 32, 3)   # the view is free again


def test_a_closed_object_has_no_picture(offscreen):
    robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=offscreen)
    robot.close()
    other = rk.Robot("robotik.robots.generic.arm6.robot_6axis")
    with pytest.raises(rk.RobotikError, match="no view"):
        other.picture()
    other.close()


def test_a_vector_env_shows_its_first_copy(offscreen, plugins):
    scenario = plugins / "HelloWorld" / "scenarios" / "hello.scenario.yaml"
    with rk.rl.VectorEnv(scenario, count=4, max_steps=20, view=offscreen) as env:
        env.reset()
        for _ in range(5):
            env.step(np.zeros((4, env.action_size), dtype=np.float32))
        assert drawn(env.picture(160, 120)) > 0


def test_an_environment_renders_rgb_arrays(plugins):
    scenario = plugins / "HelloWorld" / "scenarios" / "hello.scenario.yaml"
    try:
        env = rk.rl.Environment(scenario, render_mode="rgb_array", render_size=(160, 120), max_steps=20)
    except rk.RobotikError as error:
        pytest.skip(f"no OpenGL context without a window: {error}")
    try:
        env.reset(seed=2)
        env.step(env.action_low * 0)
        assert env.render().shape == (120, 160, 3)
        assert "rgb_array" in env.metadata["render_modes"]
    finally:
        env.close()


def test_an_unknown_render_mode_is_refused(plugins):
    with pytest.raises(ValueError, match="render_mode"):
        rk.rl.Environment(plugins / "HelloWorld" / "scenarios" / "hello.scenario.yaml", render_mode="video")
