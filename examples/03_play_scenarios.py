#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Play a scenario once, then many times (every combination of inputs and seeds), and save the report.

Usage: python3 examples/03_play_scenarios.py [--gui | --plot]
(needs `pip install -e .`, and the native part, python3 bindings/build.py, or robotik-run: set ROBOTIK_BIN).
--gui shows the first run in a window of RobotIK, in real time; --plot shows the robot, the desk and the people
with matplotlib (pip install matplotlib). Both need the native part.

rk.run() or rk.Mission.load()? Both play a scenario of RobotIK:

- rk.Mission.load(path) (02_plan_mission.py) gives you the scenario stopped at 0 s. Python owns the clock: it
  steps, asks questions (holds), gives goals (achieve), then asks for the verdict (run). Use it to drive or study
  one run.
- rk.run(path) plays the scenario from 0 s to its end in one call, as the program robotik-run does, and returns
  its verdict: you cannot act during the run. It is the test of a scenario, and an Experiment is many rk.run():
  thousands of runs, one line each. With the native part built, it runs in this process; else it starts
  robotik-run.
"""

import argparse
from pathlib import Path

import _plugins
import pyrobotik as rk

# A scenario of the Reception package: a visitor arrives at a hotel desk, the robot must check them in.
SCENARIO = _plugins.folder() / "Reception/scenarios/check_in.scenario.yaml"
REPORT = Path("check_in.report.json")  # in the current folder


def play_once(view: rk.Window | rk.Plot | None) -> None:
    """Play the scenario once, shown in `view` if any."""
    # The inputs are the values the scenario declares it can change: here, the name of the host. The seed fixes the
    # random draws (when the visitor arrives, how they walk): the same seed gives the same run. The run ends when
    # the visitor has left (stop_when of the scenario file).
    result = rk.run(SCENARIO, seed=3, inputs={"host": "Durand"}, view=view)
    print("one run passed:", result.passed)
    for check in result.checks:  # each assertion of the scenario, and whether it held
        print("  ", check)


def play_many() -> None:
    """Play the scenario 60 times and save the report."""
    # Every combination of 2 hosts, 3 arrival times (s, before or after the appointment) and 10 seeds: 60 runs, as
    # fast as possible, without a window, one per core at the same time (jobs=1: one after the other). A run that
    # passes with one seed can fail with another: that is what we look for.
    experiment = rk.Experiment(SCENARIO,
                               inputs={"host": ["Martin", "Durand"], "arrival": [-600, 0, 600]},
                               seeds=range(10))
    print("playing 60 runs without a window...")
    report = experiment.run()

    # The report is the list of the results. report.failures are the runs that failed: replay one with its seed and
    # its inputs, with rk.run().
    print(f"{len(report.results)} runs, passed: {report.passed}, failures: {len(report.failures)}")

    # Save the report as JSON, to read it later or compare it with the next version of the robot.
    report.save(REPORT)
    print("report saved in", REPORT.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument("--gui", action="store_true", help="show the first run in a window of RobotIK, in real time")
    shown.add_argument("--plot", action="store_true", help="the same, drawn simply by matplotlib (no OpenGL)")
    options = parser.parse_args()
    # Both views take the same arguments: rk.Window draws the meshes with OpenGL, rk.Plot the bodies with matplotlib.
    View = rk.Window if options.gui else rk.Plot if options.plot else None
    if View is None:
        play_once(None)
    else:
        # The view closes when the first run ends: the 60 runs after it are not shown.
        with View("A visitor checks in at the hotel desk", speed=1.0) as view:
            play_once(view)
    play_many()
