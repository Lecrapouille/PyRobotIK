#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Give a goal to the planner of a scenario: put the red cube in the box, then check it is there.

Usage: python3 examples/02_plan_mission.py [--gui | --plot]
(needs `pip install -e .` and the native part: python3 bindings/build.py). --gui shows the scenario in a window of
RobotIK, in real time; --plot shows the arm, the cube and the box with matplotlib (pip install matplotlib).

A Mission is a scenario that Python steps: load it, then advance it, ask the world questions and give goals between
the steps. To play a scenario to its end in one call and only read the verdict, use rk.run() (03_play_scenarios.py).
"""

import argparse

import _plugins
import pyrobotik as rk

# A scenario of the PickAndPlace package of RobotIK. Its world has a 6-axis arm with a suction cup, a red cube and an
# open box. Its controller is a planner: it knows the actions of the robot (pick, place...) written in PDDL, a
# language of planning.
SCENARIO = _plugins.folder() / "PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml"


def main(view: rk.Window | rk.Plot | None) -> None:
    """Give the goal and check it; `view` shows the scenario, or None."""
    # 1. Load the scenario. Nothing has moved yet: the clock of the scenario is at 0 s. `with` closes the mission
    #    at the end of the block, like a C++ destructor at the end of a scope.
    with rk.Mission.load(SCENARIO, view=view) as mission:
        print("clock:", mission.time, "s, status:", mission.status)

        # 2. Ask a question about the world. "inside" is a query of RobotIK: is the cube in the volume of the box?
        print("is the cube in the box?", mission.holds("(inside red_cube box)"))

        # 3. Give a goal, in PDDL: "(in red_cube box)". The planner finds the actions (move above the cube, pick
        #    it, move above the box, place it), runs them, and plans again if one fails. achieve() advances the
        #    simulation by steps of 0.01 s until the goal is reached (True) or the planner gives up (False), at
        #    most 60 s of simulated time (timeout=60.0).
        print("goal reached:", mission.achieve("(in red_cube box)"))
        print("clock:", round(mission.time, 2), "s, status:", mission.status)

        # 4. Ask the world again: the physics, not the planner, says where the cube is now.
        print("is the cube in the box?", mission.holds("(inside red_cube box)"))

        # 5. Play the scenario to its end and take its verdict: each assertion it declares (no collision, the
        #    estimates of the robot are right...).
        result = mission.run()
        print("verdict:", result)
        for check in result.checks:
            print("  ", check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument("--gui", action="store_true", help="show the scenario in a window of RobotIK, in real time")
    shown.add_argument("--plot", action="store_true", help="the same, drawn simply by matplotlib (no OpenGL)")
    options = parser.parse_args()
    # Both views take the same arguments: rk.Window draws the meshes with OpenGL, rk.Plot the bodies with matplotlib.
    View = rk.Window if options.gui else rk.Plot if options.plot else None
    if View is None:
        main(None)
    else:
        # The view is opened before the mission and closed after it. It only watches: the run is the same with and
        # without it.
        with View("The planner puts the red cube in the box", speed=1.0) as view:
            main(view)
