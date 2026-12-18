#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Learn joint targets that fold the arm (as 05a), then watch in 3D the arm before and after learning.

The 3D version of 05a_rl_random_search.py. The learning runs first, without drawing (128 copies are too many to
watch). Then one arm plays the targets learnt: matplotlib draws it (examples/_view3d.py).

Usage: python3 examples/05b_rl_random_search_3d.py [--save rl.gif]
(needs the native part, python3 bindings/build.py, numpy and matplotlib: pip install numpy matplotlib)
"""

import argparse
import importlib
import sys
from pathlib import Path

# Let the script find pyrobotik, 05a and the 3D view without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pyrobotik as rk  # noqa: E402
from _view3d import ARM6_LINKS, ArmView  # noqa: E402

# The name of 05a starts with a digit: `import` cannot write it, import_module can.
learning = importlib.import_module("05a_rl_random_search")

FRAME = 0.04          # seconds of simulation per image: 25 images per second
EPISODE = 1.5         # s: the length of an episode of the learning (30 actions of 0.05 s)

HERE = Path.cwd()     # the GIF is written here

# 1. Learn, as in 05a: the targets of the joints that bring the tool close to the base.
targets = learning.learn()
print("best targets", targets)

# 2. Play them on one arm: the robot of the HelloWorld scenario, robot_6axis. It starts straight up, as in each
#    episode of the learning, and its joints go to the targets learnt.
robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")
robot.joints.targets = targets

# 3. The 3D view. The base is a fixed mark: the reward is minus the distance from the tool to it.
view = ArmView("The arm plays the targets it learnt: fold, tool close to the base")
view.mark([robot.pose("base_link").position], "base (the tool must come close)", color="tab:green", size=80)


def update(frame: int) -> bool:
    """One image: advance the arm by 40 ms, draw it, and show the distance the reward measures."""
    robot.run(FRAME)
    links = [robot.pose(link).position for link in ARM6_LINKS]
    distance = sum(v * v for v in links[-1]) ** 0.5   # the base is at the origin
    view.draw(links, robot.time, f"tool to base: {distance:.2f} m")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--save", metavar="FILE", help="write the animation to a GIF file instead of a window")
    options = parser.parse_args()
    view.play(update, FRAME, options.save and str(HERE / options.save), max_frames=round(2 * EPISODE / FRAME))
