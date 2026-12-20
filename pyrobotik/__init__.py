# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Python for RobotIK: robots, missions, scenarios, tests and reinforcement learning in a few lines.

RobotIK (https://github.com/Lecrapouille/Robotik) simulates robots and judges their missions. PyRobotIK gives it to
Python at two levels. The native part (`Robot`, `Mission`, `rl`) runs RobotIK in this process; build it once with
`python3 bindings/build.py`. The process part (`run`, `Experiment`, `Simulation`) drives the programs of RobotIK
and needs only ROBOTIK_BIN.

    import pyrobotik as rk

    robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")     # robotics
    robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
    robot.run(2)

    q = robot.ik("tool0", position=(0.4, 0, 0.5))                  # kinematics

    mission = rk.Mission.load("PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml")
    mission.achieve("(in red_cube box)")                            # autonomy

    assert rk.run("HelloWorld/scenarios/reach.scenario.yaml").passed               # validation
    rk.run("my_package/scenarios/greeter.scenario.yaml", backend=MySimulator())    # another simulator
    env = rk.rl.VectorEnv("HelloWorld/scenarios/hello.scenario.yaml", count=128)   # reinforcement learning

    with rk.Window("pick") as window:                                # see it in 3D (rk.Plot: matplotlib)
        rk.Mission.load("PickAndPlace/scenarios/pick_and_place.scenario.yaml", view=window).run()

Documentation: doc/README.md of the repository.
"""

from typing import Any

from ._host import RobotikError
from ._mission import Mission
from ._plot import Plot
from ._report import Check, Report, Result
from ._robot import Camera, Joint, JointLimits, Joints, Robot, RobotView, Sensor, Sensors
from ._running import Experiment, run
from ._simulation import Backend, Simulation, Snapshot
from ._viewer import Offscreen, Window
from .external import Answer, ExternalError, Pose, Run, Sentence

__version__ = "0.5.0"

# The names live in private modules: show them as `pyrobotik.X` in messages, `help()` and tracebacks.
for _public in (Backend, Camera, Check, Experiment, Joint, JointLimits, Joints, Mission, Offscreen, Plot, Report, Result,
                Robot, RobotView, RobotikError, Sensor, Sensors, Simulation, Snapshot, Window, run):
    _public.__module__ = __name__
del _public

__all__ = [
    "Answer",
    "Backend",
    "Camera",
    "Check",
    "Experiment",
    "ExternalError",
    "Joint",
    "JointLimits",
    "Joints",
    "Mission",
    "Offscreen",
    "Plot",
    "Pose",
    "Report",
    "Result",
    "Robot",
    "RobotView",
    "RobotikError",
    "Run",
    "Sensor",
    "Sensors",
    "Sentence",
    "Simulation",
    "Snapshot",
    "Window",
    "rl",
    "run",
]


def __getattr__(name: str) -> Any:
    # rk.rl is imported at its first use: it imports numpy, and gymnasium when installed.
    if name == "rl":
        import importlib

        return importlib.import_module(".rl", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
