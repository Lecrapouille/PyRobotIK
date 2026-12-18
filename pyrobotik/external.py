# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of RobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Play a RobotIK scenario with another simulator.

A scenario whose physics is `backend: external` is played by RobotIK on what another simulator sends: its time, where
its robot and its objects are, what its robot said. RobotIK runs the story (the people) and judges the assertions; the
other simulator moves the people as the answers say. A RobotIK host listens on a TCP port and speaks JSON-RPC 2.0, one
JSON object per line (RobotIK: doc/reference/external-simulator.md): `robotik-run --external <port>` without a window,
`robotik-sim --external <port>` to watch the run.

    from pyrobotik.external import Pose, Sentence, Session

    with Session.launch("my_package/scenarios/greeter.scenario.yaml") as session:   # or Session(port=7600)
        answer = session.reset(poses={"robot": robot_pose(), "visitor": visitor_pose()})
        while running:
            answer = session.step(now, poses={"robot": robot_pose()}, said=[Sentence("robot", "hello", "Hello!")])
            for actor in answer.actors.values():
                move_person(actor.id, actor.position, actor.heading, actor.shown)

The runs of an experiment are played one after the other on one session: `next()` tells each run, then None.
`runs()` lists them without playing any, and `next(index)` plays the run of an index, again if it was played.

    with Session.launch("my_package/experiments/greeter.experiment.yaml") as session:
        while (run := session.next()) is not None:
            prepare_world(run.inputs)
            answer = session.reset(poses=...)

Calls block until RobotIK answers, which takes about a millisecond: an asyncio program may call them from its event
loop.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time as clock
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["Actor", "Answer", "Check", "ExternalError", "Pose", "Run", "Sentence", "Session"]

# How long a launched host may take to listen, and a client to connect.
CONNECT_TIMEOUT_S = 30.0
CONNECT_RETRY_S = 0.1
# How long a launched host that closed the connection may take to exit, before it is said to have left.
EXIT_WAIT_S = 2.0
# Exit codes of a host that ended normally: every assertion passed, or not.
HOST_EXIT_CODES = (0, 2)


class ExternalError(RuntimeError):
    """The RobotIK host could not be reached, refused a message, left, or crashed."""


@dataclass(frozen=True)
class Pose:
    """Where an entity is: a position (m, world frame) and a (w, x, y, z) unit quaternion."""

    position: tuple[float, float, float]
    orientation: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)

    @staticmethod
    def from_yaw(x: float, y: float, z: float, yaw: float) -> Pose:
        """A pose turned about Z only (rad, 0 faces +X)."""
        return Pose((x, y, z), (math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)))


@dataclass(frozen=True)
class Sentence:
    """A sentence: who said it, its id for the conditions (said speaker id), the words, to whom."""

    speaker: str
    id: str
    text: str
    to: str = ""


@dataclass(frozen=True)
class Actor:
    """An actor as the story shows it now: where it is, its heading (rad), whether it is shown, its speed (m/s), and
    what it says now (empty when silent)."""

    id: str
    position: tuple[float, float, float]
    heading: float
    shown: bool
    speed: float
    speech: str


@dataclass(frozen=True)
class Check:
    """An assertion of the scenario: its verdict (PENDING, PASS, FAIL), and whether it looks good now."""

    name: str
    phase: str
    verdict: str
    ok: bool
    detail: str
    time: float


@dataclass(frozen=True)
class Answer:
    """The answer to a message: the actors now, what happened since the last answer, and the assertions.

    `outcome` is "running" until the run ends (timeout, stop condition, assertion failed, interrupted); `passed` is
    None until then, and then True when every assertion passed.
    """

    time: float
    actors: dict[str, Actor]
    said: list[Sentence]
    log: list[str]
    checks: list[Check]
    outcome: str
    passed: bool | None

    @property
    def finished(self) -> bool:
        return self.outcome != "running"


@dataclass(frozen=True)
class Run:
    """A run to play: its rank among `count` runs, its case, its scenario, its seed, and the value of each input of
    the scenario as text, defaults included.

    In the list of `Session.runs()`, the run is not opened yet: its seed is None when it takes the one of its
    scenario, and its inputs are only those it gives, the others taking their default."""

    index: int
    count: int
    case: str
    scenario: str
    seed: int | None
    inputs: dict[str, str]


class Session:
    """A connection to a RobotIK host that plays a scenario with this program.

    Not thread-safe: send the messages from one thread. `close()` or the `with` block ends the session, and stops the
    host that `launch` started.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 7600, *, timeout: float = CONNECT_TIMEOUT_S):
        """Connect to a host already listening (robotik-sim --external <port>), waiting for it up to `timeout`."""
        self._process: subprocess.Popen[str] | None = None
        self._socket = _connect(host, port, timeout)
        self._stream = self._socket.makefile("rw", encoding="utf-8", newline="\n")
        self._last_id = 0

    @classmethod
    def launch(
        cls,
        scenario: str | os.PathLike,
        executable: str | os.PathLike = "robotik-run",
        *,
        options: Sequence[str] = (),
        timeout: float = CONNECT_TIMEOUT_S,
    ) -> Session:
        """Start `executable` (robotik-run, or robotik-sim to watch) on `scenario` and a free port, and connect.

        `scenario` may be an experiment, for robotik-run: play its runs with `next()`.

        `options` go on its command line, as `["--exit-with-client"]` for robotik-sim to exit with the session.
        """
        found = shutil.which(str(executable))
        if found is None:
            raise ExternalError(f"{executable} not found: give its path, or put it on the PATH")
        process = subprocess.Popen(
            [found, str(scenario), "--external", "0", *options], stderr=subprocess.PIPE, text=True, bufsize=1
        )
        port = _listening_port(process, timeout)
        session = cls("127.0.0.1", port, timeout=timeout)
        session._process = process
        return session

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *_exception: object) -> None:
        self.close()

    def close(self) -> None:
        """End the session, and wait for a launched host to exit.

        robotik-run exits at once and prints its report; robotik-sim stays open for its window to be looked at, and
        exits when it is closed.

        Raises:
            ExternalError: the launched host crashed, or exited on an error.
        """
        if self._stream is not None:
            try:
                self._stream.write(json.dumps({"jsonrpc": "2.0", "method": "quit"}) + "\n")
                self._stream.flush()
            except OSError:
                pass  # the host left already
            try:
                self._stream.close()
            except OSError:
                pass  # the quit still buffered cannot be sent: the host left already
            self._socket.close()
            self._stream = None
        process, self._process = self._process, None
        if process is not None:
            try:
                process.wait()
            except KeyboardInterrupt:
                process.kill()
                process.wait()
                raise
            if process.returncode not in HOST_EXIT_CODES:
                raise ExternalError(_ended(process))

    def runs(self) -> list[Run]:
        """The runs of the scenario or of the experiment, in the order `next()` plays them, without opening any."""
        return [_run(run) for run in self._call("runs")["runs"]]

    def next(self, index: int | None = None) -> Run | None:
        """Record the run in progress and open the next one, or the run of `index` (again if it was played; the
        next `next()` then opens the run that follows it): what to prepare before its `reset`; None when every run
        was played.

        Raises:
            ExternalError: `index` is not the one of a run, or its run does not open.
        """
        run = self._call("next", {} if index is None else {"index": index})["run"]
        return None if run is None else _run(run)

    def reset(
        self,
        *,
        seed: int | None = None,
        poses: Mapping[str, Pose] | None = None,
        joints: Mapping[str, Mapping[str, float]] | None = None,
        values: Mapping[str, float] | None = None,
    ) -> Answer:
        """Start the episode again; the actors and the props start at `poses`, the clock at 0."""
        params: dict[str, Any] = {}
        if seed is not None:
            params["seed"] = seed
        return self._send("reset", params, poses, joints, values)

    def step(
        self,
        time: float,
        *,
        poses: Mapping[str, Pose] | None = None,
        joints: Mapping[str, Mapping[str, float]] | None = None,
        values: Mapping[str, float] | None = None,
        said: Iterable[Sentence] = (),
    ) -> Answer:
        """Play the scenario up to `time` (s since the reset, always forward), after the robot said `said`."""
        params: dict[str, Any] = {"time": time}
        sentences = [{"speaker": s.speaker, "id": s.id, "text": s.text, "to": s.to} for s in said]
        if sentences:
            params["said"] = sentences
        return self._send("step", params, poses, joints, values)

    def conclude(self) -> Answer:
        """End the run now: every pending assertion gets its final verdict."""
        return self._send("conclude", {}, None, None, None)

    def _send(
        self,
        method: str,
        params: dict[str, Any],
        poses: Mapping[str, Pose] | None,
        joints: Mapping[str, Mapping[str, float]] | None,
        values: Mapping[str, float] | None,
    ) -> Answer:
        if poses:
            params["poses"] = {entity: _pose(pose) for entity, pose in poses.items()}
        if joints:
            params["joints"] = {robot: dict(positions) for robot, positions in joints.items()}
        if values:
            params["values"] = dict(values)
        return _answer(self._call(method, params))

    def _call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send a JSON-RPC request and return the `result` of its answer."""
        if self._stream is None:
            raise ExternalError("the session is closed")
        self._last_id += 1
        request: dict[str, Any] = {"jsonrpc": "2.0", "id": self._last_id, "method": method}
        if params:
            request["params"] = params
        try:
            self._stream.write(json.dumps(request) + "\n")
            self._stream.flush()
            line = self._stream.readline()
        except OSError as error:
            raise ExternalError(self._left()) from error
        if not line:
            raise ExternalError(self._left())
        answer = json.loads(line)
        if answer.get("id") != request["id"]:
            raise ExternalError(f"RobotIK answered another request than {method}: {line.strip()}")
        if "error" in answer:
            error = answer["error"]
            raise ExternalError(f"RobotIK refused {method} ({error.get('code')}): {error.get('message')}")
        return answer["result"]

    def _left(self) -> str:
        """Why the host closed the connection in the middle of the session."""
        if self._process is not None:
            try:
                self._process.wait(timeout=EXIT_WAIT_S)
            except subprocess.TimeoutExpired:
                pass
            else:
                return _ended(self._process)
        return "the RobotIK host left"


def _ended(process: subprocess.Popen[str]) -> str:
    """How a launched host ended: the signal that killed it, or its exit code."""
    name = Path(process.args[0]).name
    if process.returncode < 0:
        try:
            killer = signal.Signals(-process.returncode).name
        except ValueError:
            killer = f"signal {-process.returncode}"
        return f"{name} crashed ({killer}; its last messages are above)"
    return f"{name} exited with code {process.returncode} (its last messages are above)"


def _pose(pose: Pose) -> dict[str, list[float]]:
    """A pose as the protocol writes it."""
    return {"position": list(pose.position), "quaternion": list(pose.orientation)}


def _run(run: dict[str, Any]) -> Run:
    return Run(run["index"], run["count"], run["case"], run["scenario"], run["seed"], dict(run["inputs"]))


def _answer(answer: dict[str, Any]) -> Answer:
    return Answer(
        time=answer["time"],
        actors={
            actor["id"]: Actor(
                id=actor["id"],
                position=tuple(actor["position"]),
                heading=actor["heading"],
                shown=actor["shown"],
                speed=actor["speed"],
                speech=actor["speech"],
            )
            for actor in answer["actors"]
        },
        said=[Sentence(s["speaker"], s["id"], s["text"], s["to"]) for s in answer["said"]],
        log=list(answer["log"]),
        checks=[Check(c["name"], c["phase"], c["verdict"], c["ok"], c["detail"], c["time"]) for c in answer["checks"]],
        outcome=answer["outcome"],
        passed=answer["passed"],
    )


def _connect(host: str, port: int, timeout: float) -> socket.socket:
    """Connect, retrying while the host starts."""
    deadline = clock.monotonic() + timeout
    while True:
        try:
            return socket.create_connection((host, port), timeout=timeout)
        except ConnectionRefusedError:
            if clock.monotonic() > deadline:
                raise ExternalError(f"no RobotIK host listens on {host}:{port}") from None
            clock.sleep(CONNECT_RETRY_S)


def _listening_port(process: subprocess.Popen[str], timeout: float) -> int:
    """The port a launched host prints on its error stream; the rest of the stream goes to ours."""
    assert process.stderr is not None
    found: list[int] = []
    ready = threading.Event()

    def relay() -> None:
        # A pipe nobody reads would block the host once full: every line goes on to our error stream.
        for line in process.stderr:
            match = re.search(r"listening on port (\d+)", line)
            if match and not found:
                found.append(int(match.group(1)))
                ready.set()
            else:
                sys.stderr.write(line)
        ready.set()

    threading.Thread(target=relay, daemon=True).start()
    if not ready.wait(timeout) or not found:
        process.kill()
        process.wait()
        raise ExternalError(f"{process.args[0]} did not listen (exit code {process.returncode}; its message is above)")
    return found[0]
