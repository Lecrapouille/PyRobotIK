# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Tests of the parts that call the C interface of RobotIK (Robot, Mission, rl), skipped when librobotik-c.so is not
found (bindings/build.py)."""


import pytest

import pyrobotik as rk
from pyrobotik import _native

ARM = "robotik.robots.generic.arm6.robot_6axis"

pytestmark = pytest.mark.skipif(not _native.available(),
                                reason="the C interface of RobotIK is not found (bindings/build.py)")


@pytest.fixture
def arm():
    with rk.Robot(ARM) as robot:
        yield robot


def test_a_robot_has_named_joints(arm):
    assert arm.joints.names == [f"joint{i}" for i in range(1, 7)] and len(arm.joints) == 6
    assert arm.tool == "tool0" and arm.time == 0.0
    limits = arm.joints["joint2"].limits
    assert limits.lower < 0 < limits.upper and not arm.joints["joint2"].prismatic
    with pytest.raises(KeyError, match="no joint 'elbow'"):
        arm.joints["elbow"]


def test_the_joints_go_to_their_targets(arm):
    arm.joints.targets = [0, 0.5, 0, 1, 0, 0]
    arm.joints.targets = {"joint1": 0.2}
    assert arm.joints.targets == pytest.approx([0.2, 0.5, 0, 1, 0, 0])
    arm.run(2.0)
    assert arm.time == pytest.approx(2.0)
    assert arm.joints.positions == pytest.approx([0.2, 0.5, 0, 1, 0, 0], abs=0.02)
    assert arm.joints.reached(0.02)
    with pytest.raises(ValueError, match="2 targets for 6 joints"):
        arm.joints.targets = [0, 1]


def test_forward_and_inverse_kinematics_agree(arm):
    q = arm.ik(position=(0.4, 0.0, 0.5))
    assert q is not None and len(q) == 6
    assert arm.fk(joints=q).position == pytest.approx((0.4, 0.0, 0.5), abs=1e-3)
    start = arm.fk()
    assert arm.ik(position=start.position, orientation=start.orientation) is not None
    assert arm.ik(position=(5.0, 0.0, 0.0)) is None
    with pytest.raises(ValueError):
        arm.ik()
    with pytest.raises(rk.RobotikError, match="nope"):
        arm.fk("nope")
    with pytest.raises(rk.RobotikError, match="nope"):
        arm.ik("nope", position=(0.4, 0.0, 0.5))               # an unknown frame is not "out of reach"


def test_a_missing_model_is_an_error():
    with pytest.raises(rk.RobotikError, match="robotik.robots.none"):
        rk.Robot("robotik.robots.none.model")


def test_the_c_interface_has_the_version_of_this_module():
    from pyrobotik import _native
    assert _native.library().rk_api_version() == _native.API_VERSION


def test_a_bad_period_is_an_error_and_moves_nothing():
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis") as arm:
        with pytest.raises(rk.RobotikError, match="not positive"):
            arm.step(0.0)
        assert arm.time == 0.0
        arm.step(0.01)
        assert arm.time == pytest.approx(0.01)


def test_a_mission_reaches_a_goal_with_its_planner(plugins):
    with rk.Mission(plugins / "PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml") as mission:
        assert mission.status == "IDLE" and mission.robot.joints.names[0] == "joint1"
        assert mission.achieve("(in red_cube box)") and mission.status == "SUCCESS"
        assert mission.holds("(inside red_cube box)")
        assert mission.evaluate("(distance robot.tool0 red_cube)") is not None
        with pytest.raises(rk.RobotikError, match="did you mean 'distance'"):
            mission.evaluate("(distanse robot.tool0 red_cube)")
        result = mission.run()
        assert result.passed and result.scenario == "pick_and_place_pddl"
        with pytest.raises(rk.RobotikError, match="call reset"):
            mission.achieve("(in red_cube box)")               # the run ended with the goal
        mission.reset()
        with pytest.raises(rk.RobotikError, match="not closed"):
            mission.achieve("(in red_cube")
        assert mission.achieve("(in ?thing box)")                  # the planner chooses the object
        assert mission.holds("(inside red_cube box)")


def test_a_mission_plays_a_tree_and_refuses_a_goal(plugins):
    with rk.Mission(plugins / "HelloWorld/scenarios/skills.scenario.yaml", seed=2) as mission:
        with pytest.raises(rk.RobotikError, match="needs a PDDL domain"):
            mission.achieve("(in a b)")
        assert mission.step(0.01, 10) is False and mission.time == pytest.approx(0.1)
        result = mission.run()
        assert result.passed and result.seed == 2 and mission.finished


def test_a_vector_env_steps_every_copy(plugins):
    np = pytest.importorskip("numpy")
    with rk.rl.VectorEnv(plugins / "HelloWorld/scenarios/hello.scenario.yaml", count=4, max_steps=30,
                         observe=["time"], reward={"time": 1.0}, success=10.0) as env:
        assert (env.num_envs, env.action_size, env.observation_size) == (4, 6, 13)
        observations = env.reset()
        assert observations.shape == (4, 13) and observations[0, 12] == 0.0
        actions = np.zeros((4, 6), dtype=np.float32)
        actions[:, 1] = 0.5
        ended = []
        for _ in range(45):
            observations, rewards, terminated, truncated, infos = env.step(actions)
            ended.append((bool(terminated.all()), bool(truncated.all()), infos[0].get("end", "")))
        assert (False, True, "time limit") in ended                      # max_steps cuts at 30 actions (1.5 s)
        assert observations[:, 1] == pytest.approx([0.5] * 4, abs=0.05)


def test_an_environment_has_the_api_of_gymnasium(plugins):
    pytest.importorskip("numpy")
    env = rk.rl.Environment(plugins / "HelloWorld/scenarios/hello.scenario.yaml", max_steps=10)
    observation, info = env.reset(seed=3)
    assert observation.shape == (12,) and info == {}
    observation, reward, terminated, truncated, info = env.step(env.action_low * 0)
    assert isinstance(reward, float) and not terminated and not truncated
    env.close()


def test_a_robot_opened_alone_has_no_sensor(arm):
    assert len(arm.sensors) == 0
    with pytest.raises(KeyError, match="no sensor 'wrist_camera'"):
        arm.sensors["wrist_camera"]


def test_a_vector_env_refuses_a_scenario_whose_skills_hold_the_robot(plugins):
    pytest.importorskip("numpy")
    # The planner of this scenario runs skills that reserve the arm: the actions of the pool could not command it.
    scenario = plugins / "PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml"
    with pytest.raises(rk.RobotikError, match="reserves 'robot.arm'.*joint1"):
        rk.rl.VectorEnv(scenario, count=2, threads=2)


def test_the_end_of_an_episode_is_kept(plugins):
    np = pytest.importorskip("numpy")
    with rk.rl.VectorEnv(plugins / "HelloWorld/scenarios/hello.scenario.yaml", count=2, max_steps=3) as env:
        env.reset()
        target = np.full((2, env.action_size), 0.3, dtype=np.float32)
        for _ in range(3):
            observations, _, _, truncated, infos = env.step(target)
        assert truncated.all()
        moved = infos[1]["final_observation"]
        assert abs(moved[0]) > abs(observations[1, 0]), "the row holds the start of the next episode"
    # One copy with the API of Gymnasium: the last step gives the last observation.
    env = rk.rl.Environment(plugins / "HelloWorld/scenarios/hello.scenario.yaml", max_steps=3)
    try:
        env.reset(seed=0)
        for _ in range(3):
            observation, _, _, truncated, _ = env.step(target[0])
        assert truncated and abs(observation[0]) > 0.01
    finally:
        env.close()
