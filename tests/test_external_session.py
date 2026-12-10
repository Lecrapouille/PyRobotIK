#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of RobotIK. See LICENSING.md for details.

"""Plays the desk_external scenario of the RobotIK tests as another simulator would: the robot says hello, the
visitor answers; the CheckIn skill succeeds, the visitor walks to the desk. Then a host killed is named. With the
desk_external experiment, lists its two runs, plays them one after the other on one session, then the first one
again.
Usage: test_external_session.py <robotik-run> <desk_external.scenario.yaml> [<desk_external.experiment.yaml>]"""

import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyrobotik.external import Answer, ExternalError, Pose, Sentence, Session  # noqa: E402


def play(session: Session) -> tuple[Answer, float]:
    """Plays the desk story from a reset until it ends; returns the last answer and its time."""
    answer = session.reset(poses={"visitor": Pose.from_yaw(0.5, 1.0, 0.0, 0.0), "a_model_robotik_lacks": Pose((0, 0, 0))})
    assert answer.time == 0.0 and answer.outcome == "running" and answer.passed is None, answer
    assert answer.actors["visitor"].position[:2] == (0.5, 1.0), answer.actors["visitor"]
    heard = []
    time = 0.0
    while not answer.finished and time < 20.0:
        time = round(time + 0.05, 2)
        said = [Sentence("robot", "hello", "Hello")] if time == 0.5 else []
        values = {"(skill_succeeded CheckIn)": 1.0} if time >= 2.0 else {}
        answer = session.step(time, poses={"robot": Pose((0.0, 0.0, 0.0))}, values=values, said=said)
        heard += [(s.speaker, s.id, s.to) for s in answer.said]
    assert heard == [("visitor", "hi", "robot")], heard
    return answer, time


def main(executable: str, scenario: str, experiment: str | None) -> None:
    with Session.launch(scenario, executable) as session:
        answer, time = play(session)
        assert answer.outcome == "stop condition" and answer.passed is True, answer
        assert all(check.verdict == "PASS" for check in answer.checks), answer.checks
        visitor = answer.actors["visitor"]
        assert abs(visitor.position[0] - 1.4) < 0.15 and visitor.shown, visitor

        for refused, reason in (
            (lambda: session.step(time), "forward"),
            (lambda: session.step(time + 1.0, poses={"visitor": Pose((0, 0, 0))}), "actor"),
            (lambda: session.step(time + 1.0, values={"undeclared": 1.0}), "undeclared"),
        ):
            try:
                refused()
            except ExternalError as error:
                assert reason in str(error), error
            else:
                raise AssertionError(f"a step was accepted: {reason}")
        after = session.step(time + 0.05).time
        assert abs(after - (time + 0.05)) < 1e-9, f"a refused step moved the time: {after}"

    # A host that dies is named, with the signal that killed it, at the next message and at the close.
    session = Session.launch(scenario, executable)
    session.reset()
    os.kill(session._process.pid, signal.SIGKILL)
    for call in (lambda: session.step(0.05), session.close):
        try:
            call()
        except ExternalError as error:
            assert "crashed (SIGKILL" in str(error), error
        else:
            raise AssertionError("the death of the host went unnoticed")

    if experiment is not None:
        with Session.launch(experiment, executable) as session:
            listed = session.runs()
            assert [(run.index, run.count, run.case, run.seed) for run in listed] == [
                (0, 2, "desk", 1),
                (1, 2, "desk", 2),
            ], listed
            runs = []
            while (run := session.next()) is not None and len(runs) < 10:
                runs.append((run, play(session)[0]))
            assert [(run.index, run.count, run.case, run.seed) for run, _ in runs] == [
                (0, 2, "desk", 1),
                (1, 2, "desk", 2),
            ], runs
            assert all(answer.passed is True for _, answer in runs), runs
            again = session.next(0)
            assert (again.index, again.seed) == (0, 1), again
            assert play(session)[0].passed is True
            try:
                session.next(2)
            except ExternalError as error:
                assert "no run of index 2" in str(error), error
            else:
                raise AssertionError("a run out of the experiment was opened")
    print("external session ok")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else None)
