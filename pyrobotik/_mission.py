# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""A scenario played in this process, step by step: read its robot, give goals to its planner, judge it. Import the
names from `pyrobotik`, not from this module."""

from __future__ import annotations

import json
import os
from ctypes import c_void_p
from typing import Any

from . import _native, _viewer
from ._host import RobotikError
from ._report import Check, Result
from ._robot import RobotView

__all__ = ["Mission"]

#: The default step of the simulation (s).
STEP = 0.01


class Mission:
    """A scenario played in this process: its robots, its skills, its planner, its assertions.

    `rk.run` plays a scenario to its end in another process and gives the verdict. A `Mission` gives you the run
    while it happens: advance it, read the joints of the robot, give a new goal to the planner, evaluate a
    condition, then read the verdict. The library of the package of the scenario (its skills, its logic) is loaded
    in this process.

    Example:
        >>> import pyrobotik as rk
        >>> mission = rk.Mission.load("PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml")
        >>> mission.achieve("(in red_cube box)")
        True
        >>> mission.holds("(inside red_cube box)"), round(mission.time, 2)
        (True, 6.17)
        >>> mission.run().passed
        True

    Use `Mission.load(path)` to open one.
    """

    def __init__(self, handle: int, path: str, view: _viewer._Watch | None = None):
        self._pointer: c_void_p | None = c_void_p(handle)
        #: The scenario file.
        self.path = path
        self._robot: RobotView | None = None
        self._view = view
        self._eyes: _viewer.Offscreen | None = None

    @classmethod
    def load(cls, path: str | os.PathLike, *, seed: int | None = None,
             view: _viewer._Watch | None = None, cameras: bool = False) -> Mission:
        """Open a scenario of a RobotIK package and start it (its clock at 0).

        Args:
            path: A scenario file of a package (a folder with a `plugin.yaml` that lists it).
            seed: The seed of the random draws; None takes the seed of the scenario file.
            view: Shows the scenario in 3D, framed as its package asks: an `rk.Window` (a window, drawn by
                itself after the steps, in `run` and `achieve` too) or an `rk.Offscreen` (pictures without a
                screen, `picture`). None: no view. The view only watches: the run is the same with and without it.
            cameras: True renders the pictures of the robot cameras with OpenGL, as robotik-sim does: the
                perception of the scenario sees them, and `robot.sensors[name].read()` gives them. The run can then
                differ from a run without cameras. False (the default): the cameras get no picture, as in
                robotik-run. With a `Window` or an `Offscreen`, the cameras render in its context; else the mission
                opens its own context without a screen, which needs no other `Window` or `Offscreen` open. Step the mission in the thread that opened it.

        Raises:
            ValueError: `view` has a grid of more than one tile (a grid is for an `rl.VectorEnv`).
            RobotikError: The scenario or its package does not load; the native part is not built; `cameras` is
                True and this computer has no GPU, or the view part of RobotIK is not built.
        """
        library = _native.library()
        maker, _kept, eyes = _viewer.eyes_maker(view, cameras)
        handle = library.rk_simulation_open(os.fspath(path).encode(), _native.plugins_folder(), maker)
        if not handle:
            _viewer.abandon(view)
            if eyes is not None:
                eyes.close()
            raise RobotikError(f"Mission.load({os.fspath(path)!r}): {_native.error()}")
        mission = cls(handle, os.fspath(path), view)
        mission._eyes = eyes
        _viewer.adopt(view, mission)
        _viewer.adopt(eyes, mission)
        mission.reset(seed)
        return mission

    def _handle(self) -> c_void_p:
        if self._pointer is None:
            raise RobotikError("the mission is closed")
        return self._pointer

    def _state(self) -> dict[str, Any]:
        text = _native.library().rk_simulation_state(self._handle())
        if text is None:
            raise RobotikError(f"state: {_native.error()}")
        return json.loads(text)

    @property
    def robot(self) -> RobotView:
        """The robot of the scenario: `joints`, `fk`, `ik`, `pose`, as a `Robot`. With several robots: the only one
        is required for now."""
        if self._robot is None:
            self._robot = RobotView(self)
        return self._robot

    @property
    def time(self) -> float:
        """The clock of the scenario (s since the start)."""
        return float(_native.library().rk_simulation_time(self._handle()))

    @property
    def status(self) -> str:
        """The state of the controller (behavior tree or planner): `"IDLE"`, `"RUNNING"`, `"SUCCESS"`,
        `"FAILURE"`."""
        return self._state()["status"]

    @property
    def finished(self) -> bool:
        """True once the scenario ended: its controller ended, its `stop_when` held, or its `timeout` passed."""
        return bool(self._state()["finished"])

    @property
    def checks(self) -> list[Check]:
        """The verdict of each assertion so far."""
        return [_check(c) for c in self._state()["checks"]]

    def reset(self, seed: int | None = None) -> None:
        """Start the scenario again: its clock at 0, its world as the world file says.

        Args:
            seed: The seed of the random draws; None takes the seed of the scenario file.
        """
        status = _native.library().rk_simulation_reset(self._handle(), -1 if seed is None else int(seed))
        _native.check(status, "reset")

    def _scenes(self) -> list[c_void_p]:
        """The scene of the mission (rk_scene), for a view that draws it itself (`Plot`)."""
        return [c_void_p(_native.check_pointer(_native.library().rk_simulation_scene(self._handle()), "scene"))]

    def step(self, dt: float = STEP, count: int = 1) -> bool:
        """Advance the scenario by `count` steps of `dt` seconds, or until it ends.

        Returns:
            True when the scenario ended.
        """
        library = _native.library()
        if _viewer.live(self._view):
            # One step at a time: the window shows the scenario while it runs.
            for _ in range(count):
                ended = bool(_native.check(library.rk_simulation_step(self._handle(), dt, 1), "step"))
                self._view._follow(self.time)
                if ended:
                    return True
            return False
        status = library.rk_simulation_step(self._handle(), dt, count)
        return bool(_native.check(status, "step"))

    def run(self, timeout: float | None = None, dt: float = STEP) -> Result:
        """Advance the scenario until it ends, and return its result.

        Args:
            timeout: Stop after this many seconds of the scenario and give the final verdicts; None waits for the
                end that the scenario file sets (its `timeout`).
            dt: The step (s).
        """
        if timeout is None:
            while not self.step(dt, 1000):
                pass
        elif not self.step(dt, max(1, round(timeout / dt))):
            _native.check(_native.library().rk_simulation_conclude(self._handle()), "conclude")
        return self.result()

    def achieve(self, *goals: str, timeout: float = 60.0, dt: float = STEP) -> bool:
        """Ask the planner to reach goals, and advance the scenario until it reaches them or gives up.

        The planner chooses actions of the PDDL domain of the scenario (its `controller: { planner: { domain } }`)
        and runs the skills bound to them; it plans again when an action does not do what it should.

        Args:
            goals: PDDL literals that must all hold: `"(in red_cube box)"`, `"(not (holding gripper))"`.
            timeout: The time allowed (s of the scenario).
            dt: The step (s).

        Returns:
            True when the planner reached the goals (`status` is `"SUCCESS"`). The run then ends, as when the
            controller of a scenario succeeds: `run()` gives its verdict, `reset()` starts it again.

        Raises:
            ValueError: No goal.
            RobotikError: The run ended already, the scenario has no planner domain, a goal is not PDDL, or the
                domain and the goal do not agree (the message of RobotIK lists the problems).
        """
        if not goals:
            raise ValueError('give at least one goal, as "(in red_cube box)"')
        state = self._state()
        if state["finished"]:
            raise RobotikError(
                f"achieve: the run ended at {state['time']:g} s ({state['outcome']}): call reset() to start again"
            )
        library = _native.library()
        _native.check(library.rk_simulation_achieve(self._handle(), "\n".join(goals).encode()), "achieve")
        steps = max(1, round(timeout / dt))
        for _ in range(steps):
            if self.step(dt) or self.status != "RUNNING":
                break
        return self.status == "SUCCESS"

    def evaluate(self, condition: str) -> float | None:
        """The value of a condition of RobotIK now: `"(distance robot.tool0 red_cube)"`, `"time"`, a metric.

        Returns:
            Its value (1.0 or 0.0 for a comparison); None when it has no answer now.

        Raises:
            RobotikError: The condition does not compile (an unknown query or entity).
        """
        text = _native.library().rk_simulation_evaluate(self._handle(), condition.encode())
        if text is None:
            raise RobotikError(f"evaluate({condition!r}): {_native.error()}")
        value = json.loads(text)
        return float(value["value"]) if value["known"] else None

    def holds(self, condition: str) -> bool:
        """True when a condition of RobotIK holds now: `"(inside red_cube box)"`."""
        text = _native.library().rk_simulation_evaluate(self._handle(), condition.encode())
        if text is None:
            raise RobotikError(f"holds({condition!r}): {_native.error()}")
        value = json.loads(text)
        return bool(value["known"] and value["holds"])

    def result(self) -> Result:
        """The result of the run so far: the verdicts are final once `finished` is True."""
        state = self._state()
        return Result(
            scenario=state["scenario"],
            case="default",
            seed=int(state["seed"]),
            inputs={},
            passed=bool(state["passed"]),
            outcome=state["outcome"],
            time=float(state["time"]),
            checks=[_check(c) for c in state["checks"]],
            raw=state,
        )

    def picture(self, width: int = 640, height: int = 480) -> Any:
        """A picture of the scenario from the camera of its view (RGB, top row first).

        Returns:
            A numpy array of shape (height, width, 3) of uint8; bytes in the same order when numpy is missing.

        Raises:
            RobotikError: The mission was opened without a view.
        """
        return _viewer.picture_of(self._view, self.time, width, height)

    def close(self) -> None:
        """Free the scenario and its library. A `with` block calls it."""
        if getattr(self, "_pointer", None) is not None:
            if self._view is not None:
                self._view._detach(self)
            if self._eyes is not None:
                self._eyes._detach(self)
            _native.library().rk_simulation_close(self._pointer)
            self._pointer = None
            if self._eyes is not None:
                self._eyes.close()
                self._eyes = None

    def __enter__(self) -> Mission:
        return self

    def __exit__(self, *_exception: object) -> None:
        self.close()

    def __del__(self) -> None:
        self.close()

    def __repr__(self) -> str:
        if self._pointer is None:
            return f"Mission({self.path!r}, closed)"
        state = self._state()
        return f"Mission({state['scenario']!r}, time={state['time']:g}, status={state['status']!r})"


def _check(c: dict[str, Any]) -> Check:
    return Check(c["name"], c["phase"], c["verdict"], bool(c["ok"]), c["detail"], float(c["time"]),
                 c.get("value"), c.get("expected", ""))
