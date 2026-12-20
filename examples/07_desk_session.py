#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""A pretend simulator that plays the desk_external scenario of RobotIK, step by step with a Session.

The same simulator as 06_desk_bridge.py, written with the low level: this program owns
the loop. Prefer 06_desk_bridge.py (a Backend) unless your program must own the loop.

The pretend simulator has a robot that does not move. It says hello at 0.5 s;
its CheckIn skill succeeds at 2 s. RobotIK plays the visitor: she answers,
then walks to the desk. Every half second, the script prints where she is:
a real simulator moves its person there.

Without an argument it starts robotik-run of the RobotIK build on desk_external.scenario.yaml of the RobotIK
repository (set ROBOTIK_DIR when it is not next to this one). Give robotik-sim with --executable to watch the run.
"""

import argparse

import _plugins

from pyrobotik.external import Pose, Sentence, Session

STEP = 0.05  # s: 20 messages per second is enough for people who walk
END = 20.0  # s


def main(executable: str, scenario: str) -> None:
    # The robot of this pretend simulator does not move: at the origin, facing x.
    robot = {"robot": Pose.from_yaw(0.0, 0.0, 0.0, 0.0)}
    # 1. Start robotik-run (or robotik-sim, to watch) with --external, and connect to it.
    with Session.launch(scenario, executable) as session:
        # 2. Start the run: tell RobotIK where things are at time 0.
        answer = session.reset(poses=robot)
        # 3. Your loop: at each step, send what your simulator did, and read what RobotIK answers.
        for i in range(1, int(END / STEP) + 1):
            now = round(i * STEP, 2)
            # What the robot of the simulator does.
            said = [Sentence("robot", "hello", "Hello!", "visitor")] if now == 0.5 else []
            values = {"(skill_succeeded CheckIn)": 1.0 if now >= 2.0 else 0.0}
            answer = session.step(now, poses=robot, values=values, said=said)

            # 4. The answer: what the people of the story said, and where they are. A real simulator moves them.

            for sentence in answer.said:
                print(f"{answer.time:6.2f} s  {sentence.speaker} says '{sentence.text}'")
            if i % int(0.5 / STEP) == 0:
                for actor in answer.actors.values():
                    x, y, _ = actor.position
                    print(f"{answer.time:6.2f} s  {actor.id} at ({x:5.2f}, {y:5.2f}), {actor.speed:.2f} m/s")
            if answer.finished:
                break

        # 5. The scenario did not end by itself: ask RobotIK to conclude and give its verdict.
        if not answer.finished:
            answer = session.conclude()
        print(f"outcome: {answer.outcome}, passed: {answer.passed}")
        for check in answer.checks:
            print(f"  {'ok  ' if check.ok else 'FAIL'} {check.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scenario", nargs="?", help="a scenario file; default: desk_external.scenario.yaml")
    parser.add_argument("--executable", help="robotik-run or robotik-sim; default: robotik-run of the RobotIK build")
    options = parser.parse_args()
    main(options.executable or str(_plugins.robotik_run()),
         options.scenario or str(_plugins.desk() / "scenarios" / "desk_external.scenario.yaml"))
