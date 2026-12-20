#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Learn joint targets that fold the arm of HelloWorld, by random search on 128 copies of a scenario.

Each copy tries one candidate: a target for every joint, kept for the whole episode. The reward is minus the
distance between the tool and the base of the robot, at each step. The best candidate of a generation is the
centre of the next one, with half the spread. The 128 copies run together in the C++ threads of RobotIK.

Usage: python3 examples/05_rl_random_search.py [--gui | --plot] [<a .scenario.yaml of the arm>]
(needs `pip install -e .`, the native part, python3 bindings/build.py, and numpy). --gui shows the first 16 copies
while they learn, side by side in a window of RobotIK, in real time; then one arm plays the targets learnt. --plot
shows the same with matplotlib (pip install matplotlib).
"""

import argparse
from pathlib import Path

import _plugins
import numpy as np

import pyrobotik as rk

SCENARIO = _plugins.folder() / "HelloWorld/scenarios/hello.scenario.yaml"
STEPS = 30        # actions per episode: 1.5 s with the default control period of 0.05 s
GENERATIONS = 5


def learn(scenario: str | Path = SCENARIO, view: rk.Window | rk.Plot | None = None) -> dict[str, float]:
    """Find joint targets that bring the tool close to the base of the arm; return them by joint name.

    `view` shows the first copies while they learn: as many as its grid has tiles.
    """
    # 1. 128 copies of the scenario, stepped together in C++ threads. In reinforcement learning, each copy is an
    #    "environment": it takes an action (here, a target per joint) and gives back an observation and a reward.
    #    The reward is a condition of RobotIK, with a weight: -1 × the distance between the tool and the base.
    #    Higher is better, so the arm learns to fold. An episode ends after STEPS actions.
    env = rk.rl.VectorEnv(scenario, count=128, seed=1, max_steps=STEPS,
                          reward={"(distance robot.tool0 robot.base_link)": -1.0}, view=view)
    rng = np.random.default_rng(0)

    # 2. Random search, the simplest learning: start from 0, try 128 random variations around the best,
    #    keep the one with the highest total reward, then search closer (half the spread) around it.
    best = np.zeros(env.action_size, dtype=np.float32)
    spread = 1.0
    for generation in range(GENERATIONS):
        # One candidate per copy: a row of the array, one target per joint.
        candidates = best + spread * rng.standard_normal((env.num_envs, env.action_size)).astype(np.float32)
        candidates[0] = best                       # keep the best one in the race

        # 3. Play one episode in the 128 copies at once, and add the rewards of each copy.
        env.reset()
        returns = np.zeros(env.num_envs)
        for _ in range(STEPS):
            _, rewards, _, _, _ = env.step(candidates)
            returns += rewards

        # 4. The best candidate, kept within the limits of the joints, is the centre of the next generation.
        best = np.clip(candidates[np.argmax(returns)], env.action_low, env.action_high)
        spread *= 0.5
        print(f"generation {generation}: best return {returns.max():.2f}, mean {returns.mean():.2f}")

    targets = {name: round(float(value), 2) for name, value in zip(env.joint_names, best)}
    env.close()
    return targets


def show(targets: dict[str, float], View: type[rk.Window] | type[rk.Plot], seconds: float = 3.0) -> None:
    """Play the targets on one arm, in a view of the class `View`, in real time."""
    # The robot of the HelloWorld scenario, robot_6axis. It starts straight up, as in each episode, and its joints
    # go to the targets learnt: the tool comes close to the base.
    with View("The arm plays the targets it learnt", speed=1.0, trail="tool0") as view:
        with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=view) as robot:
            robot.joints.targets = targets
            robot.run(seconds)
            print("tool to base:", round(sum(v * v for v in robot.fk("tool0").position) ** 0.5, 2), "m")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scenario", nargs="?", default=SCENARIO, help="the scenario of the copies")
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument("--gui", action="store_true", help="watch 16 copies learn in a window of RobotIK, then the arm play the targets")
    shown.add_argument("--plot", action="store_true", help="the same, drawn simply by matplotlib (no OpenGL)")
    options = parser.parse_args()
    # Both views take the same arguments: rk.Window draws the meshes with OpenGL, rk.Plot the bodies with matplotlib.
    View = rk.Window if options.gui else rk.Plot if options.plot else None
    if View is None:
        best = learn(options.scenario)
    else:
        # A grid of 4 x 4 tiles: copy 0 (the best of the last generation) at the top left, then 15 new candidates.
        # The view outlives the copies: learn() closes them before it returns.
        with View("The first 16 copies of each generation", grid=(4, 4), speed=1.0) as view:
            best = learn(options.scenario, view)
    print("best targets", best)
    if View is not None:
        show(best, View)
