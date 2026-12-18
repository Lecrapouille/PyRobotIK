#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Watch the planner of a scenario move a red cube into a box, in 3D.

The 3D version of 02a_plan_mission.py. RobotIK simulates the arm and plans; matplotlib draws (examples/_view3d.py).

PyRobotIK does not give the position of an object yet (ROADMAP.md: sensors). The script draws the cube at its
start, at the tool while the gripper holds it, then in the box: it asks RobotIK which of the three is true.

Usage: python3 examples/02b_plan_mission_3d.py [--save mission.gif]
(needs the native part, python3 bindings/build.py, and matplotlib: pip install matplotlib)
"""

import argparse
import sys
from pathlib import Path

# Let the script find pyrobotik, _plugins and the 3D view without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _plugins  # noqa: E402
import pyrobotik as rk  # noqa: E402
from _view3d import ARM6_LINKS, ArmView  # noqa: E402

FRAME = 0.04  # seconds of simulation per image: 25 images per second
# Where the world file puts the cube and the box (PickAndPlace/worlds/pick_place_cell.world.yaml), in metres.
CUBE_START = (0.40, 0.20, 0.02)
BOX = (0.40, -0.20, 0.04)

HERE = Path.cwd()  # the GIF is written here
# 1. Load the scenario, as in 02a.
_plugins.go()
mission = rk.Mission.load("PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml")

# 2. The 3D view: the box is a fixed mark, the cube a mark that moves.
view = ArmView("The planner puts the red cube in the box", limits=(0.7, 0.7, 1.2))
view.mark([BOX], "box", color="tab:brown", marker="s", size=400)
move_cube = view.moving_mark("red cube", color="tab:red")
move_cube(CUBE_START)


def update(frame: int) -> bool:
    """One image: advance the mission, draw the arm and the cube. False when the mission ended."""
    if frame == 0:
        # 3. Give the goal. With a short timeout, achieve() returns after one image; the planner keeps working
        #    and each step() below lets it go on.
        mission.achieve("(in red_cube box)", timeout=FRAME)
    elif mission.status == "RUNNING":
        mission.step(FRAME)
    else:
        return False
    # 4. Draw the arm: forward kinematics of each link of the robot of the scenario.
    links = [mission.robot.pose(link).position for link in ARM6_LINKS]
    # 5. Draw the cube: ask RobotIK if the suction cup holds it, or if it is in the box.
    if mission.holds("(holding gripper)"):
        move_cube(links[-1])
    elif mission.holds("(inside red_cube box)"):
        move_cube(BOX)
    view.draw(links, mission.time, mission.status)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--save", metavar="FILE", help="write the animation to a GIF file instead of a window")
    options = parser.parse_args()
    view.play(update, FRAME, options.save and str(HERE / options.save), max_frames=round(30 / FRAME))
    print("verdict:", mission.run())
