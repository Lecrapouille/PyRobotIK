#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Learn joint targets that fold the arm of HelloWorld, by random search on 128 copies of a scenario.

Each copy tries one candidate: a target for every joint, kept for the whole episode. The reward is minus the
distance between the tool and the base of the robot, at each step. The best candidate of a generation is the
centre of the next one, with half the spread. The 128 copies run together in the C++ threads of RobotIK.

Usage: python3 examples/05a_rl_random_search.py [<HelloWorld/scenarios/hello.scenario.yaml>]
(needs the native part, python3 bindings/build.py, and numpy). The same, with the result in 3D:
05b_rl_random_search_3d.py.
"""

import sys
from pathlib import Path

import numpy as np

# Let the script find pyrobotik and _plugins without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _plugins  # noqa: E402
import pyrobotik as rk  # noqa: E402

SCENARIO = "HelloWorld/scenarios/hello.scenario.yaml"
STEPS = 30        # actions per episode: 1.5 s with the default control period of 0.05 s
GENERATIONS = 5


def learn(scenario: str = SCENARIO) -> dict[str, float]:
    """Find joint targets that bring the tool close to the base of the arm; return them by joint name."""
    # 1. Go to the folder of the plugin packages of RobotIK: the paths of scenarios start there (HelloWorld/...).
    _plugins.go()

    # 2. 128 copies of the scenario, stepped together in C++ threads. In reinforcement learning, each copy is an
    #    "environment": it takes an action (here, a target per joint) and gives back an observation and a reward.
    #    The reward is a condition of RobotIK, with a weight: -1 × the distance between the tool and the base.
    #    Higher is better, so the arm learns to fold. An episode ends after STEPS actions.
    env = rk.rl.VectorEnv(scenario, count=128, seed=1, max_steps=STEPS,
                          reward={"(distance robot.tool0 robot.base_link)": -1.0})
    rng = np.random.default_rng(0)

    # 3. Random search, the simplest learning: start from 0, try 128 random variations around the best,
    #    keep the one with the highest total reward, then search closer (half the spread) around it.
    best = np.zeros(env.action_size, dtype=np.float32)
    spread = 1.0
    for generation in range(GENERATIONS):
        # One candidate per copy: a row of the array, one target per joint.
        candidates = best + spread * rng.standard_normal((env.num_envs, env.action_size)).astype(np.float32)
        candidates[0] = best                       # keep the best one in the race

        # 4. Play one episode in the 128 copies at once, and add the rewards of each copy.
        env.reset()
        returns = np.zeros(env.num_envs)
        for _ in range(STEPS):
            _, rewards, _, _, _ = env.step(candidates)
            returns += rewards

        # 5. The best candidate, kept within the limits of the joints, is the centre of the next generation.
        best = np.clip(candidates[np.argmax(returns)], env.action_low, env.action_high)
        spread *= 0.5
        print(f"generation {generation}: best return {returns.max():.2f}, mean {returns.mean():.2f}")

    targets = {name: round(float(value), 2) for name, value in zip(env.joint_names, best)}
    env.close()
    return targets


if __name__ == "__main__":
    print("best targets", learn(*sys.argv[1:2]))
