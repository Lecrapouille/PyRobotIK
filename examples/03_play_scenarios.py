#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Play a scenario once, then many times (every combination of inputs and seeds), and save the report.

Usage: python3 examples/03_play_scenarios.py (set ROBOTIK_BIN, or build the native part, so that robotik-run is found)
"""

import sys
from pathlib import Path

# Let the script find pyrobotik and _plugins without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _plugins  # noqa: E402
import pyrobotik as rk  # noqa: E402

HERE = Path.cwd()  # the report is saved here
# 1. Go to the folder of the plugin packages of RobotIK: the paths of scenarios start there (Reception/...).
_plugins.go()

# A scenario of the Reception package: a visitor arrives at a hotel desk, the robot must check them in.
# Unlike 01 and 02, Python does not step this scenario: rk.run() starts the program robotik-run, which plays it
# to the end and writes a report. Python reads the report.
SCENARIO = "Reception/scenarios/check_in.scenario.yaml"

# 2. Play it once. The inputs are the values the scenario declares it can change: here, the name of the host.
#    The seed fixes the random draws (when the visitor arrives, how they walk): the same seed gives the same run.
result = rk.run(SCENARIO, seed=3, inputs={"host": "Durand"})
print("one run passed:", result.passed)
for check in result.checks:  # each assertion of the scenario, and whether it held
    print("  ", check)

# 3. Play it many times: every combination of 2 hosts, 3 arrival times (s, before or after the appointment) and
#    10 seeds, so 60 runs. A run that passes with one seed can fail with another: that is what we look for.
report = rk.Experiment(SCENARIO,
                       inputs={"host": ["Martin", "Durand"], "arrival": [-600, 0, 600]},
                       seeds=range(10)).run()
# 4. The report is the list of the results. report.failures are the runs that failed: replay one with its seed.
print(f"{len(report.results)} runs, passed: {report.passed}, failures: {len(report.failures)}")
# 5. Save the report as JSON, to read it later or compare it with the next version of the robot.
report.save(HERE / "check_in.report.json")
print("report saved in", HERE / "check_in.report.json")
