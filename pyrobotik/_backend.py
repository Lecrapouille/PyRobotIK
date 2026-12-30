# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Play a scenario with your simulator: you write a `Backend` once, `run` and `Experiment` run the loop. Import the names
from `pyrobotik`, not from this module."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from . import _host
from ._report import Report
from .external import Answer, ExternalError, Pose, Run, Sentence, Session

__all__ = ["Backend", "Snapshot"]


@dataclass(frozen=True)
class Snapshot:
    """What your simulator measures at one moment, for RobotIK.

    Every field is optional: send what the scenario needs. A name the world file does not have is ignored, so you
    can send all the models of your simulator.

    Example:
        >>> now = Snapshot(time=1.25, poses={"robot": Pose((0.0, 0.0, 0.0))}, values={"(skill_succeeded CheckIn)": 1})

    Attributes:
        time: The time of your simulator since the reset (s). Ignored in the snapshot of `Backend.reset`.
        poses: Where your entities are, by id. At a reset: the robots, the props and the actors (where they start).
            At a step: the robots only.
        joints: The joint positions of each robot (rad or m): `{"robot": {"joint1": 0.3}}`.
        values: The metrics and the answers to the queries that the scenario declares (`physics.metrics`,
            `physics.queries`), by name.
        said: What your robot said since the last snapshot. Ignored in the snapshot of `Backend.reset`.
    """

    time: float = 0.0
    poses: Mapping[str, Pose] = field(default_factory=dict)
    joints: Mapping[str, Mapping[str, float]] = field(default_factory=dict)
    values: Mapping[str, float] = field(default_factory=dict)
    said: Sequence[Sentence] = ()


class Backend:
    """Your simulator, as PyRobotIK drives it. Derive from it and write `advance`; `reset` and `apply` are optional.

    Give it to `rk.run(path, backend=...)`, or to `rk.Experiment(path, backend=...)` for many runs. The scenario
    file has `physics: { backend: external }`: RobotIK plays the story and judges the assertions, your simulator
    owns the physics and the time. The three methods are called in this order, for each run:

    1. `reset(run)`: put your world back at its start, for this run (its seed, its inputs); return where your
       entities are.
    2. `apply(answer)`: move the people of your simulator where RobotIK put them.
    3. `advance()`: move your simulator forward by one step; return what it measures. Then `apply` again, until
       the run ends.

    You do not have to derive from this class: any object with the three methods works.

    Example:
        >>> class StillRobot(Backend):
        ...     '''A robot that does not move; RobotIK plays the story around it.'''
        ...     def reset(self, run):
        ...         self.time = 0.0
        ...         return Snapshot(poses={"robot": Pose((0.0, 0.0, 0.0))})
        ...     def advance(self):
        ...         self.time += 0.05
        ...         return Snapshot(time=self.time, poses={"robot": Pose((0.0, 0.0, 0.0))})
        ...     def apply(self, answer):
        ...         for actor in answer.actors.values():
        ...             pass  # move the person actor.id to actor.position, facing actor.heading
    """

    def reset(self, run: Run) -> Snapshot:
        """Put your world back at its start for `run`, and return where your entities are.

        Read `run.inputs` to build the variant of the run (a visitor who comes from the back, a cube 10 cm to the
        left), and `run.seed` to draw your own random values. The default returns an empty snapshot: the entities
        start where the world file puts them.
        """
        return Snapshot()

    def advance(self) -> Snapshot:
        """Move your simulator forward by one step, and return what it measures.

        The time of the snapshot must grow at each call. A step of 0.05 s (20 steps per second) is enough for people
        who walk.
        """
        raise NotImplementedError("write the advance() method of your Backend: move your simulator by one step")

    def apply(self, answer: Answer) -> None:
        """Move the people of your simulator as `answer` says (`answer.actors`), make them say `answer.said`.

        The default does nothing.
        """


def play(
    path: str | os.PathLike,
    backend: Backend,
    *,
    seed: int | None = None,
    inputs: Mapping[str, _host.InputValue] | None = None,
    executable: str | os.PathLike | None = None,
    verbose: bool = False,
) -> Report:
    """Play a scenario, or every run of an experiment file, with `robotik-run --external` and a backend.

    Raises:
        RobotikError: robotik-run is not found.
        ExternalError: The scenario does not load, RobotIK refused a snapshot (a time that does not grow, a value
            the scenario does not declare...), or the host crashed.
    """
    program = _host.find("robotik-run", executable)
    with tempfile.TemporaryDirectory(prefix="pyrobotik-") as folder:
        report = Path(folder) / "report.json"
        options = [*_host.arguments(seed, inputs), "--report", str(report)]
        if verbose:
            options.append("--trace")
        with Session.launch(path, program, options=options, quiet=not verbose) as session:
            while (run := session.next()) is not None:
                _play_run(session, run, backend)
        if not report.exists():
            raise ExternalError(f"{os.fspath(path)}: robotik-run wrote no report")
        return Report.load(report)


def _play_run(session: Session, run: Run, backend: Backend) -> None:
    """Play one run from its reset to its end."""
    start = backend.reset(run)
    answer = session.reset(poses=start.poses, joints=start.joints, values=start.values)
    backend.apply(answer)
    while not answer.finished:
        now = backend.advance()
        answer = session.step(now.time, poses=now.poses, joints=now.joints, values=now.values, said=now.said)
        backend.apply(answer)
