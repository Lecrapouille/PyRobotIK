#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Drive a simulated 6-axis arm: move its joints, read where its tool is, ask which joint values reach a point.

Usage: python3 examples/01a_drive_robot.py
(needs the native part: python3 bindings/build.py). The same, drawn in 3D: 01b_drive_robot_3d.py.
"""

import sys
from pathlib import Path

# Let the script find pyrobotik without `pip install` (the folder above examples/).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pyrobotik as rk  # noqa: E402

# 1. Load a robot.
#    The name is a model of RobotIK: the pack robotik.robots.generic.arm6, its robot robot_6axis (an URDF file).
#    RobotIK builds the arm and its physics (MuJoCo) inside this Python process. Time does not move yet.
robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")
print("joints:", robot.joints.names)

# 2. Give each joint a target angle, in radians (1 rad is about 57 degrees).
#    A target is where the motor of the joint goes; the joint does not jump there.
robot.joints.targets = [0, 0.5, 0, 1, 0, 0]

# 3. Let 2 seconds of simulation pass. The motors move the joints toward their targets.
robot.run(2)
print("positions after 2 s:", [round(q, 3) for q in robot.joints.positions])

# 4. Forward kinematics: from the angles of the joints, where is the tool?
#    "tool0" is the frame at the end of the arm. The position is in metres, in the frame of the base of the robot.
print("tool at:", [round(v, 3) for v in robot.fk("tool0").position])

# 5. A joint can also be driven alone, by its name. step() advances the simulation by 10 ms.
robot.joints["joint2"].target = 0.3
robot.step()

# 6. Inverse kinematics: the opposite question. Which angles put the tool at x = 0.4 m, y = 0, z = 0.5 m?
#    ik() only computes the angles; it does not move the robot. Give them as targets to move it.
q = robot.ik("tool0", position=(0.4, 0, 0.5))
print("angles that put the tool at (0.4, 0, 0.5):", [round(v, 3) for v in q])

robot.joints.targets = q
robot.run(2)
print("tool after 2 s:", [round(v, 3) for v in robot.fk("tool0").position])
