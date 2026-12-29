# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""The 3D view of RobotIK from Python: pictures without a screen (rk.Offscreen) of a robot, a mission and the
learning environments. Skipped without the view part of RobotIK or without an OpenGL context (EGL). The window
(rk.Window) needs a screen: it is not tested here."""

import pytest

import pyrobotik as rk
import pyrobotik._viewer
from pyrobotik import _host, _native

np = pytest.importorskip("numpy")

#: The colour behind the scene of RobotIK (RenderedScene::BACKGROUND), in bytes.
BACKGROUND = np.array([31, 36, 46])


def _view_built() -> bool:
    if not _native.available():
        return False
    build = _host.build_folder()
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


def test_the_path_of_the_tool_and_the_marks_are_drawn(offscreen):
    offscreen.set_trail("tool0")
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=offscreen) as robot:
        # The arm stands straight up: the shoulder leans it, the tool draws an arc.
        robot.joints.targets = [0, 0.8, 0, 0, 0, 0]
        robot.run(1.5)
        with_path = robot.picture(320, 240)
        offscreen.set_trail(None)
        without = robot.picture(320, 240)
        assert (with_path != without).any()
        offscreen.mark(rk.Pose((0.4, 0.0, 0.3)))
        assert (robot.picture(320, 240) != without).any()
        offscreen.clear_marks()
        assert (robot.picture(320, 240) == without).all()


def test_a_wrong_path_or_mark_is_refused(offscreen):
    with pytest.raises(ValueError):
        offscreen.set_trail("tool0", 1)
    with pytest.raises(ValueError):
        offscreen.mark((0.4, 0.0))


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
    offscreen._follow = lambda now, scene=None: drawn.append(now)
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


@pytest.fixture
def grid():
    try:
        view = rk.Offscreen(grid=(2, 2))
    except rk.RobotikError as error:
        pytest.skip(f"no OpenGL context without a window: {error}")
    yield view
    view.close()


def test_a_grid_shows_the_first_copies_side_by_side(grid, plugins):
    scenario = plugins / "HelloWorld" / "scenarios" / "hello.scenario.yaml"
    with rk.rl.VectorEnv(scenario, count=6, max_steps=0, view=grid) as env:
        observations = env.reset()
        before = env.picture(192, 192)
        # Copy 0 holds its joints where they are; the others turn their first joint, more and more.
        actions = observations[:, : env.action_size].copy()
        actions[:, 0] += 0.6 * np.arange(env.num_envs, dtype=np.float32)
        for _ in range(30):
            env.step(actions)
        after = env.picture(192, 192)
    assert after.shape == (192, 192, 3)
    changed = np.abs(after.astype(int) - before.astype(int)).sum(axis=2) > 6
    tiles = [changed[r * 96:(r + 1) * 96, c * 96:(c + 1) * 96].mean() for r in range(2) for c in range(2)]
    assert tiles[0] < 0.01 and min(tiles[1:]) > 0.01, tiles


def test_a_grid_is_for_the_copies_of_a_vector_env(grid, plugins):
    with pytest.raises(ValueError, match="VectorEnv"):
        rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=grid)
    with pytest.raises(ValueError, match="VectorEnv"):
        rk.run(plugins / "HelloWorld/scenarios/reach.scenario.yaml", view=grid)
    with pytest.raises(ValueError, match="column"):
        rk.Offscreen(grid=(0, 2))


def test_the_pace_starts_again_after_a_reset(monkeypatch):
    # A window that never opens: only the pace of the steps is tested, with a clock of the wall that the test moves.
    window = rk.Window.__new__(rk.Window)
    window.speed, window._start, window._last_now = 1.0, None, 0.0
    wall = [0.0]
    slept = []
    monkeypatch.setattr(pyrobotik._viewer.time, "monotonic", lambda: wall[0])

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        wall[0] += seconds

    monkeypatch.setattr(pyrobotik._viewer.time, "sleep", sleep)
    for episode in range(2):
        for step in range(1, 11):
            window._wait(0.05 * step)   # each episode starts again at 0.05 s, as after VectorEnv.reset()
    assert sum(slept) == pytest.approx(2 * 0.45)


def test_the_scenario_chooses_whether_its_cameras_see(offscreen, plugins):
    truth = plugins / "PickAndPlace" / "scenarios" / "pick_and_place_pddl.scenario.yaml"
    sensed = plugins / "PickAndPlace" / "scenarios" / "pick_and_place_vision.scenario.yaml"
    # perception: truth draws no camera, even with a view.
    with rk.Mission.load(truth, view=offscreen) as blind:
        camera = blind.robot.sensors["wrist_camera"]
        assert isinstance(camera, rk.Camera) and camera.type == "camera"
        blind.step(0.01, 20)
        assert camera.read() is None
    # perception: sensed draws the cameras in the context of the view.
    with rk.Mission.load(sensed, view=offscreen) as mission:
        mission.step(0.01, 20)
        picture = mission.robot.sensors["wrist_camera"].read()
        assert picture.ndim == 3 and picture.shape[2] == 3 and picture.dtype == np.uint8
        assert picture.any()
    # Without the view, a sensed scenario needs a context of the mission: RobotIK has one at a time.
    with pytest.raises(rk.RobotikError, match="one OpenGL context"):
        rk.Mission.load(sensed)
    # A truth scenario needs no context: it opens while the view holds it.
    with rk.Mission.load(truth):
        pass


def test_a_sensed_mission_without_a_view_draws_in_its_own_context(plugins):
    scenario = plugins / "PickAndPlace" / "scenarios" / "pick_and_place_vision.scenario.yaml"
    try:
        mission = rk.Mission.load(scenario)
    except rk.RobotikError as error:
        pytest.skip(f"no OpenGL context without a window: {error}")
    with mission:
        mission.step(0.01, 20)
        picture = mission.robot.sensors["wrist_camera"].read()
        assert picture.shape[2] == 3 and picture.any()
    with rk.Offscreen():   # the context of the mission is closed with it
        pass


def test_robotik_run_refuses_a_scenario_that_reads_pictures(robotik_bin, plugins):
    # robotik-run has no OpenGL: the run would be blind, so it does not load.
    scenario = plugins / "PickAndPlace" / "scenarios" / "pick_and_place_vision.scenario.yaml"
    with pytest.raises(rk.RobotikError, match="needs rendered pictures"):
        rk.run(scenario, executable=robotik_bin / "robotik-run")


def test_every_copy_of_a_vector_env_sees_when_the_scenario_reads_pictures(offscreen, plugins):
    sensed = plugins / "PickAndPlace" / "scenarios" / "pick_and_place_vision.rl.yaml"
    # Copy 0 is shown; the others only see. The C++ threads step them, the pictures are drawn after the step.
    with rk.rl.VectorEnv(sensed, count=3, threads=3, view=offscreen) as env:
        env.reset()
        assert env.camera("wrist_camera") is None
        actions = np.zeros((3, env.action_size), dtype=np.float32)
        for _ in range(2):
            env.step(actions)
        pictures = env.camera("wrist_camera")
        assert pictures.shape[0] == 3 and pictures.shape[3] == 3 and pictures.dtype == np.uint8
        assert all(picture.any() for picture in pictures)
        with pytest.raises(rk.RobotikError, match="no sensor"):
            env.camera("nope")
    truth = plugins / "PickAndPlace" / "scenarios" / "pick_and_place.rl.yaml"
    with rk.rl.VectorEnv(truth, count=2, view=offscreen) as blind:
        blind.reset()
        blind.step(np.zeros((2, blind.action_size), dtype=np.float32))
        blind.step(np.zeros((2, blind.action_size), dtype=np.float32))
        assert blind.camera("wrist_camera") is None


def test_pick_and_place_passes_with_its_camera(offscreen, plugins):
    # The perception reads real pictures: the cup that hides the cube near the grasp must not move the belief.
    scenario = plugins / "PickAndPlace" / "scenarios" / "pick_and_place_vision.scenario.yaml"
    with rk.Mission.load(scenario, view=offscreen) as mission:
        result = mission.run()
    assert result.passed, result.failures
