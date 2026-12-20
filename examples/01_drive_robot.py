#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Drive a simulated 6-axis arm: move its joints, read where its tool is, ask which joint values reach a point.

Usage: python3 examples/01_drive_robot.py [--gui | --plot]
(needs `pip install -e .` and the native part: python3 bindings/build.py). --gui shows the arm in a window of
RobotIK, in real time, with the path of its tool and the point it must reach; --plot shows the same with matplotlib
(pip install matplotlib): the links as lines, no OpenGL needed.

Units: every number is in SI units, as in RobotIK: metres, radians, seconds. Python has no unit types (no
std::chrono): a duration is a float in seconds, an angle a float in radians; the docstrings say which.
"""

import argparse

import pyrobotik as rk


def main(view: rk.Window | rk.Plot | None) -> None:
    """Drive the arm; `view` shows it, or None."""
    # 1. Load a robot. The name is a model of RobotIK: the pack robotik.robots.generic.arm6, its robot robot_6axis
    #    (an URDF file). RobotIK builds the arm and its physics (MuJoCo) inside this Python process. The clock of
    #    the simulation is at 0 s and does not move until you step it.
    #    `with` closes the robot at the end of the block, like a C++ destructor at the end of a scope.
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=view) as robot:
        print("joints:", robot.joints.names)

        # 2. Give each joint a target angle, in radians (1 rad is about 57 degrees).
        #    A target is where the motor of the joint goes; the joint does not jump there.
        robot.joints.targets = [0, 0.5, 0, 1, 0, 0]

        # 3. Let 2 seconds of simulated time pass: 200 steps of 0.01 s (robot.run(2, dt=0.01)). The motors move the
        #    joints toward their targets. Without a window, this takes a few milliseconds of real time; with
        #    the window (speed=1.0), 2 real seconds, so that you see the arm move.
        robot.run(2)
        print("positions after 2 s:", [round(q, 3) for q in robot.joints.positions])

        # 4. Forward kinematics: from the angles of the joints, where is the tool?
        #    "tool0" is the frame at the end of the arm. The position is in metres, in the frame of the base.
        print("tool at:", [round(v, 3) for v in robot.fk("tool0").position])

        # 5. A joint can also be driven alone, by its name. step() advances the simulation by one step of 0.01 s.
        robot.joints["joint2"].target = 0.3
        robot.step()

        # 6. Inverse kinematics: the opposite question. Which angles put the tool at x = 0.4 m, y = 0, z = 0.5 m?
        #    ik() only computes the angles; it does not move the robot. Give them as targets to move it.
        q = robot.ik("tool0", position=(0.4, 0, 0.5))
        print("angles that put the tool at (0.4, 0, 0.5):", [round(v, 3) for v in q])
        if view is not None:
            view.mark((0.4, 0, 0.5))  # three small axes where the tool must go

        robot.joints.targets = q
        robot.run(2)
        print("tool after 2 s:", [round(v, 3) for v in robot.fk("tool0").position])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument("--gui", action="store_true", help="show the arm in a window of RobotIK, in real time")
    shown.add_argument("--plot", action="store_true", help="the same, drawn simply by matplotlib (no OpenGL)")
    options = parser.parse_args()
    # Both views take the same arguments: rk.Window draws the meshes with OpenGL, rk.Plot the bodies with matplotlib.
    View = rk.Window if options.gui else rk.Plot if options.plot else None
    if View is None:
        main(None)
    else:
        # The view is opened before the robot (the robot loads its 3D models into a window) and outlives it: the
        # robot closes at the end of main, the view after. speed=1.0 makes the steps wait for the wall clock;
        # trail="tool0" draws the path of the tool.
        with View("A 6-axis arm", speed=1.0, trail="tool0") as view:
            main(view)
