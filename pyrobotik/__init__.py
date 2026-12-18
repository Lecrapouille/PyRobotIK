# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Python for RobotIK: play robot scenarios, test them, connect your own simulator.

RobotIK (https://github.com/Lecrapouille/Robotik) simulates robots and judges their missions: a scenario file says
what exists, what happens, and which assertions must hold. PyRobotIK plays these files from Python and gives back the
verdicts. It needs a built RobotIK: set ROBOTIK_BIN to its folder of programs (`<RobotIK>/build/linux-gcc-debug/bin`)
or put that folder on the PATH.

Play a scenario:

    import pyrobotik as rk

    result = rk.run("HelloWorld/scenarios/reach.scenario.yaml")
    print(result.passed, result.outcome)

Play many runs:

    report = rk.Experiment("HelloWorld/scenarios/reach.scenario.yaml", seeds=range(10)).run()
    print(report)

Play a scenario with your simulator: write a `Backend`, give it to `run` or `Simulation`.

    rk.run("my_package/scenarios/greeter.scenario.yaml", backend=MySimulator())

`pyrobotik.external.Session` is the step-by-step protocol under `Simulation`.

Documentation: doc/README.md of the repository.
"""

from ._host import RobotikError
from ._report import Check, Report, Result
from ._running import Experiment, run
from ._simulation import Backend, Simulation, Snapshot
from .external import Answer, ExternalError, Pose, Run, Sentence

__version__ = "0.2.0"

# The names live in private modules: show them as `pyrobotik.X` in messages, `help()` and tracebacks.
for _public in (Backend, Check, Experiment, Report, Result, RobotikError, Simulation, Snapshot, run):
    _public.__module__ = __name__
del _public

__all__ = [
    "Answer",
    "Backend",
    "Check",
    "Experiment",
    "ExternalError",
    "Pose",
    "Report",
    "Result",
    "RobotikError",
    "Run",
    "Sentence",
    "Simulation",
    "Snapshot",
    "run",
]
