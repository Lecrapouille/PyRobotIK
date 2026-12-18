#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Watch a simulated 6-axis arm move in 3D: its tool goes to four points, one after the other, and draws its path.

The 3D version of 01a_drive_robot.py. RobotIK simulates the arm; matplotlib draws it (examples/_view3d.py).

Usage: python3 examples/01b_drive_robot_3d.py [--save arm.gif]
(needs the native part, python3 bindings/build.py, and matplotlib: pip install matplotlib)
"""

import argparse
import sys
from pathlib import Path

# Let the script find pyrobotik and the 3D view without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pyrobotik as rk  # noqa: E402
from _view3d import ARM6_LINKS, ArmView  # noqa: E402

# Where the tool goes, in metres, in the frame of the base of the robot.
POINTS = [(0.5, 0.0, 0.6), (0.3, 0.4, 0.4), (-0.2, 0.5, 0.8), (0.4, -0.3, 0.3)]
SECONDS_PER_POINT = 2.0
FRAME = 0.04  # seconds of simulation per image: 25 images per second

# 1. Load the robot, as in 01a.
robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")

# 2. Inverse kinematics: the joint angles for each point, computed once before the animation.
goals = [robot.ik("tool0", position=point) for point in POINTS]
frames_per_point = round(SECONDS_PER_POINT / FRAME)

# 3. The 3D view: the points to reach are fixed red marks.
view = ArmView("A 6-axis arm goes to four points")
view.mark(POINTS, "points to reach")


def update(frame: int) -> bool:
    """One image: change the targets when it is time, advance the simulation, draw the arm where it is."""
    # 4. Every 2 seconds, the next point: its angles become the targets of the joints.
    if frame % frames_per_point == 0:
        robot.joints.targets = goals[frame // frames_per_point]
    # 5. Advance the simulation by one image (40 ms): the motors move the joints.
    robot.run(FRAME)
    # 6. Forward kinematics of every link, from the base to the tool: these points are the line drawn.
    view.draw([robot.pose(link).position for link in ARM6_LINKS], robot.time)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--save", metavar="FILE", help="write the animation to a GIF file instead of a window")
    options = parser.parse_args()
    view.play(update, FRAME, options.save, max_frames=frames_per_point * len(POINTS))
