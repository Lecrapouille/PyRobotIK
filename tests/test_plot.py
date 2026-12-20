# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""The view drawn by matplotlib (rk.Plot), without a screen (the backend Agg): a robot, a mission, rk.run and the
copies of a VectorEnv. Skipped without the native part, matplotlib or numpy."""

import pytest

import pyrobotik as rk
from pyrobotik import _native

np = pytest.importorskip("numpy")
matplotlib = pytest.importorskip("matplotlib")
matplotlib.use("Agg")

pytestmark = pytest.mark.skipif(not _native.available(), reason="the native part is not built (bindings/build.py)")

ARM = "robotik.robots.generic.arm6.robot_6axis"
WHITE = 255


def drawn(picture) -> int:
    """How many pixels are not white."""
    return int((picture < WHITE - 5).any(axis=2).sum())


def names(plot: rk.Plot) -> dict[str, str]:
    """The bodies of the first tile of a plot: their kind by name."""
    return {body["name"]: body["kind"] for body in plot._tiles[0].bodies}


def test_a_robot_draws_its_links_its_path_and_the_marks():
    with rk.Plot("arm", trail="tool0") as plot:
        with rk.Robot(ARM, view=plot) as robot:
            first = robot.picture(320, 240)
            robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
            robot.run(1.0)
            plot.mark((0.4, 0, 0.5))
            picture = robot.picture(320, 240)
            assert picture.shape == (240, 320, 3)
            assert drawn(picture) > 0 and (picture != first).any()   # the arm moved
            kinds = names(plot)
            assert kinds["base_link"] == kinds["tool0"] == "link"
            path = next(iter(plot._tiles[0].trails.values()))
            assert len(path) > 10
            # The end of the path is the tool, where the kinematics puts it.
            assert path[-1] == pytest.approx(robot.fk("tool0").position, abs=1e-3)


def test_a_mission_draws_its_objects(plugins):
    with rk.Plot() as plot:
        with rk.Mission.load(plugins / "PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml", view=plot) as mission:
            mission.step(count=10)
            kinds = names(plot)
            assert kinds["red_cube"] == "box"
            assert kinds["box"] == "container"
            assert mission.picture(160, 120).shape == (120, 160, 3)
    assert not plot.is_open


def test_run_draws_its_scene_during_the_run(plugins):
    with rk.Plot() as plot:
        result = rk.run(plugins / "Reception/scenarios/check_in.scenario.yaml", seed=3, view=plot)
        assert result.passed
        assert "actor" in names(plot).values() and plot._now > 1.0
        # The scene went with the run: the plot keeps its last picture and reads nothing more.
        assert plot._tiles[0].scene is None


def close_by_user(plot: rk.Plot) -> None:
    """Do what the user does when they close the window of the figure (Agg has no window: pretend it has one)."""
    plot._window = True
    plot._plt.close(plot._figure)


def test_a_figure_closed_by_the_user_stops_the_run(plugins):
    with rk.Plot() as plot:
        follow = plot._follow

        def closed_at_one_second(now, scene=None):
            follow(now, scene)
            if now >= 1.0:
                close_by_user(plot)

        plot._follow = closed_at_one_second
        with pytest.raises(KeyboardInterrupt, match="closed the Plot"):
            rk.run(plugins / "Reception/scenarios/check_in.scenario.yaml", seed=3, view=plot)
        assert 1.0 <= plot._now < 1.1   # the run stopped at the next step, not at its end


def test_a_mission_goes_on_without_a_figure_closed_by_the_user(plugins):
    with rk.Plot() as plot:
        with rk.Mission.load(plugins / "HelloWorld/scenarios/hello.scenario.yaml", view=plot) as mission:
            mission.step(count=2)
            close_by_user(plot)
            with pytest.raises(KeyboardInterrupt):
                mission.step(count=5)
            mission.step(count=5)   # caught: the steps go on without the figure, once
            assert not plot.is_open


def test_a_grid_shows_the_first_copies(plugins):
    with rk.Plot(grid=(2, 2)) as plot:
        with rk.rl.VectorEnv(plugins / "HelloWorld/scenarios/hello.scenario.yaml", count=6, max_steps=20,
                             view=plot) as env:
            env.reset()
            env.step(np.zeros((6, env.action_size), dtype=np.float32))
            assert all(tile.bodies for tile in plot._tiles)
            assert env.picture(200, 200).shape == (200, 200, 3)


def test_wrong_arguments_are_refused():
    with pytest.raises(ValueError, match="2 points"):
        rk.Plot(trail_points=1)
    with pytest.raises(ValueError, match="speed"):
        rk.Plot(speed=0)
    with rk.Plot(grid=(2, 1)) as plot, pytest.raises(ValueError, match="grid"):
        rk.Robot(ARM, view=plot)
