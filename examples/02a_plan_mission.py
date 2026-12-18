#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Give a goal to the planner of a scenario: put the red cube in the box, then check it is there.

Usage: python3 examples/02a_plan_mission.py
(needs the native part: python3 bindings/build.py). The same, drawn in 3D: 02b_plan_mission_3d.py.
"""

import sys
from pathlib import Path

# Let the script find pyrobotik and _plugins without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _plugins  # noqa: E402
import pyrobotik as rk  # noqa: E402

# 1. Go to the folder of the plugin packages of RobotIK: the paths of scenarios start there (PickAndPlace/...).
_plugins.go()

# 2. Load a scenario. Its world has a 6-axis arm with a suction cup, a red cube and an open box.
#    Its controller is a planner: it knows the actions of the robot (pick, place...) written in PDDL, a language
#    of planning. Nothing has moved yet: the clock of the scenario is at 0 s.
mission = rk.Mission.load("PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml")
print("clock:", mission.time, "s, status:", mission.status)

# 3. Ask a question about the world. "inside" is a query of RobotIK: is the cube in the volume of the box?
print("is the cube in the box?", mission.holds("(inside red_cube box)"))

# 4. Give a goal, in PDDL: "(in red_cube box)". The planner finds the actions (move above the cube, pick it,
#    move above the box, place it), runs them, and plans again if one fails. achieve() advances the simulation
#    until the goal is reached (True) or the planner gives up (False).
print("goal reached:", mission.achieve("(in red_cube box)"))
print("clock:", round(mission.time, 2), "s, status:", mission.status)

# 5. Ask the world again: the physics, not the planner, says where the cube is now.
print("is the cube in the box?", mission.holds("(inside red_cube box)"))

# 6. The verdict of the scenario: each assertion it declares (no collision, the estimates of the robot are right...).
result = mission.run()
print("verdict:", result)
for check in result.checks:
    print("  ", check)
