# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of RobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Play a RobotIK scenario with another simulator, one step at a time.

A scenario whose physics is `backend: external` is played by RobotIK on what another simulator sends: its time, where
its robot and its objects are, what its robot said. RobotIK runs the story (the people) and judges the assertions; the
other simulator moves the people as the answers say. A RobotIK host listens on a TCP port and speaks JSON-RPC 2.0, one
JSON object per line (RobotIK: doc/reference/10-external-simulator.md): `robotik-run --external <port>` without a window,
`robotik-sim --external <port>` to watch the run.

This module is the low level: your program sends each step. Most programs prefer a `pyrobotik.Backend`: `rk.run` then runs
the loop below for a `pyrobotik.Backend`. Use `Session` when your program must own the loop (a simulator that calls
you, an asyncio program, a run you watch in robotik-sim).

    from pyrobotik.external import Pose, Sentence, Session

    with Session.launch("my_package/scenarios/greeter.scenario.yaml") as session:   # or Session(port=7600)
        answer = session.reset(poses={"robot": robot_pose(), "visitor": visitor_pose()})
        while not answer.finished:
            answer = session.step(now(), poses={"robot": robot_pose()}, said=[Sentence("robot", "hello", "Hello!")])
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

import collections
import json
import math
import os
import re
import socket
import subprocess
import sys
import threading
import time as clock
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ._host import RobotikError, ended, find, scenario_file
from ._report import Check

__all__ = ["Actor", "Answer", "Check", "ExternalError", "Pose", "Run", "Sentence", "Session"]

#: How long a launched host may take to listen, and a client to connect (s).
CONNECT_TIMEOUT_S = 30.0
CONNECT_RETRY_S = 0.1
#: How long a launched host that closed the connection may take to exit, before it is said to have left (s).
EXIT_WAIT_S = 2.0
#: Exit codes of a host that ended normally: every assertion passed, or not.
HOST_EXIT_CODES = (0, 2)
#: How many lines of the error stream of a quiet host are kept, to quote them in an error.
KEPT_LINES = 50


class ExternalError(RobotikError):
    """The RobotIK host could not be reached, refused a message, left, or crashed.

    A message the host refuses changes nothing: the session stays usable. A host that left or crashed ends the
    session; the message names the signal that killed it.
    """


@dataclass(frozen=True)
class Pose:
    """Where an entity is: a position and an orientation.

    Example:
        >>> Pose((0.4, 0.0, 0.5))                       # no rotation
        Pose(position=(0.4, 0.0, 0.5), orientation=(1.0, 0.0, 0.0, 0.0))
        >>> facing_left = Pose.from_yaw(1.0, 2.0, 0.0, math.pi / 2)   # a quarter turn to the left

    Attributes:
        position: (x, y, z) in the world frame (m). Z points up.
        orientation: A unit quaternion (w, x, y, z). (1, 0, 0, 0) is no rotation.
    """

    position: tuple[float, float, float]
    orientation: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)

    @staticmethod
    def from_yaw(x: float, y: float, z: float, yaw: float) -> Pose:
        """A pose at (x, y, z) (m), turned about the vertical axis by `yaw` (rad; 0 faces +X, pi/2 faces +Y)."""
        return Pose((x, y, z), (math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)))


@dataclass(frozen=True)
class Sentence:
    """A sentence said by the robot or by a person.

    Attributes:
        speaker: The id of who said it (an entity of the world file).
        id: The id of the sentence, for the conditions: `(said robot hello)` is true once the robot said `hello`.
        text: The words.
        to: The id of who it is said to; empty for everyone.
    """

    speaker: str
    id: str
    text: str
    to: str = ""


@dataclass(frozen=True)
class Actor:
    """A person (an actor of the story) as RobotIK shows it now.

    Move the person of your simulator here at each answer.

    Attributes:
        id: Its id in the world file.
        position: (x, y, z) of its feet in the world frame (m).
        heading: Where it faces (rad; 0 faces +X).
        shown: False while the story hides it (it left the scene).
        speed: How fast it moves (m/s), to choose its walk animation.
        speech: What it says now; empty when it is silent.
    """

    id: str
    position: tuple[float, float, float]
    heading: float
    shown: bool
    speed: float
    speech: str


@dataclass(frozen=True)
class Answer:
    """The answer of RobotIK to a `reset`, a `step` or a `conclude`.

    Attributes:
        time: The time of the scenario (s since the reset).
        actors: Each person by id, where the story puts it now.
        said: What the people said since the last answer.
        log: What happened in the story since the last answer, line by line (events started, done, failed).
        checks: The verdict of each assertion so far.
        outcome: `"running"` until the run ends; then why it ended (`"timeout"`, `"stop condition"`, ...).
        passed: None while the run goes on; then True when every assertion passed.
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
        """True once the run ended: stop sending steps, call `next()` for the next run."""
        return self.outcome != "running"


@dataclass(frozen=True)
class Run:
    """A run to play: one scenario, one seed, one value for each input.

    In the list of `Session.runs()`, the run is not opened yet: its seed is None when it takes the one of its
    scenario, and its inputs are only those it gives, the others taking their default.

    Attributes:
        index: Its rank among the runs, from 0.
        count: How many runs the scenario or the experiment has.
        case: Its case in the experiment; `"default"` for a scenario played alone.
        scenario: The id of its scenario.
        seed: The seed of its random draws.
        inputs: The value of each input of the scenario, as text, defaults included. Prepare your world for them
            before the `reset`.
    """

    index: int
    count: int
    case: str
    scenario: str
    seed: int | None
    inputs: dict[str, str]


class Session:
    """A connection to a RobotIK host that plays a scenario with your simulator.

    Open it with `Session.launch` (starts the host) or `Session(host, port)` (a host already started). Then send
    `reset` once, `step` at each step of your simulator, and read each `Answer`. Close it with `close()` or a `with`
    block: a host that `launch` started is stopped then.

    Not thread-safe: send the messages from one thread.

    Example:
        >>> with Session.launch("scenarios_only/scenarios/desk_external.scenario.yaml") as session:
        ...     answer = session.reset(poses={"visitor": Pose((0.5, 1.0, 0.0))})
        ...     answer = session.step(0.05, poses={"robot": Pose((0.0, 0.0, 0.0))})
        ...     answer.actors["visitor"].position
        (0.5, 1.0, 0.0)
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 7600, *, timeout: float = CONNECT_TIMEOUT_S):
        """Connect to a host already listening, as `robotik-sim scenario.yaml --external 7600`.

        Args:
            host: The address of the machine of the host.
            port: The TCP port given to `--external`.
            timeout: How long to wait for the host to listen (s).

        Raises:
            ExternalError: No host listens on this port after `timeout`.
        """
        self._process: subprocess.Popen[str] | None = None
        self._messages: collections.deque[str] | None = None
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
        quiet: bool = False,
    ) -> Session:
        """Start a RobotIK host on `scenario` and a free port, and connect to it.

        Args:
            scenario: A scenario file, or an experiment file, found as for `rk.run` (with robotik-run: play its runs with `next()`).
            executable: `"robotik-run"` (no window) or `"robotik-sim"` (to watch the run), or the path of one. A
                name is looked for in the folder of the environment variable ROBOTIK_BIN, else on the PATH.
            options: More arguments for its command line: `["--seed", "3"]`, `["--input", "host=Durand"]`,
                `["--report", "r.json"]`, or `["--exit-with-client"]` for robotik-sim to exit with the session.
            timeout: How long to wait for the host to listen (s).
            quiet: Hide what the host prints (its report, its trace). Its error messages are kept and quoted in the
                `ExternalError` when it fails.

        Raises:
            RobotikError: The program is not found.
            ExternalError: The host did not start, for example because the scenario does not load.
        """
        program = find(executable, executable if os.sep in str(executable) else None)
        process = subprocess.Popen(
            [program, scenario_file(scenario), "--external", "0", *options],
            stdout=subprocess.DEVNULL if quiet else None,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        messages: collections.deque[str] = collections.deque(maxlen=KEPT_LINES)
        port = _listening_port(process, timeout, messages, echo=not quiet)
        session = cls("127.0.0.1", port, timeout=timeout)
        session._process = process
        session._messages = messages if quiet else None
        return session

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *_exception: object) -> None:
        self.close()

    def close(self) -> None:
        """End the session, and wait for a launched host to exit.

        robotik-run exits at once and prints its report; robotik-sim stays open for its window to be looked at, and
        exits when it is closed. Closing twice does nothing.

        Raises:
            ExternalError: The launched host crashed, or exited on an error.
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
                raise ExternalError(self._ended(process))

    def runs(self) -> list[Run]:
        """List the runs of the scenario or of the experiment, in the order `next()` plays them, without opening
        any."""
        return [_run(run) for run in self._call("runs")["runs"]]

    def next(self, index: int | None = None) -> Run | None:
        """Record the run in progress and open the next one.

        Args:
            index: Open the run of this index instead, again if it was played. The next `next()` then opens the run
                that follows it.

        Returns:
            The run to prepare before its `reset`; None when every run was played.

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
        """Start the run again: the clock goes back to 0.

        Args:
            seed: The seed of the drawn times and branches of the story; None keeps the seed of the run.
            poses: Where your entities are, by id: a robot (its base), a prop, an actor (where it starts).
            joints: The joint positions of each robot (rad or m): `{"robot": {"joint1": 0.3}}`.
            values: The metrics and the answers to the queries the scenario declares (`physics.metrics`,
                `physics.queries`), by name: `{"(skill_succeeded CheckIn)": 1}`.

        Raises:
            ExternalError: RobotIK refused the message, or the host left.
        """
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
        """Play the scenario up to `time`, with what your simulator measures now.

        Args:
            time: The time of your simulator since the reset (s). It must move forward at each step. 20 steps per
                second are enough for people who walk.
            poses: Where your robots are (their base), by id. Props and actors move only at a reset.
            joints: The joint positions of each robot (rad or m).
            values: The metrics and the answers to the queries the scenario declares, by name. A value keeps its
                last value until you send it again; it is 0 before.
            said: What your robot said since the last step.

        Raises:
            ExternalError: RobotIK refused the message (a time that does not move forward, an unknown value...),
                or the host left. A refused step changes nothing.
        """
        params: dict[str, Any] = {"time": time}
        sentences = [{"speaker": s.speaker, "id": s.id, "text": s.text, "to": s.to} for s in said]
        if sentences:
            params["said"] = sentences
        return self._send("step", params, poses, joints, values)

    def conclude(self) -> Answer:
        """End the run now: every pending assertion gets its final verdict.

        Call it when your simulator stops before the scenario ends.
        """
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
                return self._ended(self._process)
        return "the RobotIK host left"

    def _ended(self, process: subprocess.Popen[str]) -> str:
        """How a launched host ended, with its last messages when it was quiet."""
        if self._messages is None:
            return ended(process.args[0], process.returncode) + " (its last messages are above)"
        return ended(process.args[0], process.returncode, "".join(self._messages))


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
                position=tuple(float(v) for v in actor["position"]),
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


def _listening_port(
    process: subprocess.Popen[str], timeout: float, messages: collections.deque[str], echo: bool
) -> int:
    """The port a launched host prints on its error stream. The other lines are kept in `messages`, and written on
    our error stream when `echo`."""
    assert process.stderr is not None
    found: list[int] = []
    ready = threading.Event()

    def relay() -> None:
        # A pipe nobody reads would block the host once full: every line is read until the host exits.
        for line in process.stderr:
            match = re.search(r"listening on port (\d+)", line)
            if match and not found:
                found.append(int(match.group(1)))
                ready.set()
                continue
            messages.append(line)
            if echo:
                sys.stderr.write(line)
        ready.set()

    threading.Thread(target=relay, daemon=True).start()
    if not ready.wait(timeout) or not found:
        if process.poll() is None:
            process.kill()
        process.wait()
        quoted = "" if echo else "".join(messages)
        raise ExternalError(ended(process.args[0], process.returncode, quoted) + (" (its message is above)" if echo else ""))
    return found[0]
