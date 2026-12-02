#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""A bridge to a pretend simulator: it plays the Reception story of RobotIK.

The pretend simulator has a robot that does not move. It listens to the
people: when the woman says hello, the robot registers her (it says so and
its CheckIn skill succeeds). Every second, the script prints where the
people are and what they say: a real bridge moves the people of its own
simulator there.

Usage: reception_bridge.py <robotik-story> <welcome.scenario.yaml>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyrobotik.story import Pose, Sentence, StoryPlayer  # noqa: E402

STEP = 0.05  # s: 20 messages per second is enough for people who walk
END = 30.0   # s


def main(executable: str, scenario: str) -> None:
    robot = {"robot": Pose.from_yaw(0.0, 0.0, 0.0, 0.0)}
    registered = False
    with StoryPlayer(scenario, executable) as story:
        answer = story.reset(poses=robot)
        for i in range(1, int(END / STEP) + 1):
            said = []
            # What the robot of the simulator does: it answers a greeting.
            if not registered and any(s.speaker == "woman" and s.id == "hello" for s in answer.said):
                said = [Sentence("robot", "registered", "You are registered.", "woman")]
                registered = True
            # The robot runs its skills: the bridge answers the queries of a mission.
            values = {"(skill_succeeded CheckIn)": 1.0 if registered else 0.0}
            answer = story.step(i * STEP, poses=robot, values=values, said=said)

            for sentence in answer.said:
                print(f"{answer.time:6.2f} s  {sentence.speaker} says '{sentence.text}'")
            if i % int(1.0 / STEP) == 0:
                for actor in answer.actors.values():
                    x, y, _ = actor.position
                    print(f"{answer.time:6.2f} s  {actor.id:6} at ({x:5.2f}, {y:5.2f}) {actor.clip or '-'}")
            if answer.finished:
                break

        answer = story.conclude()
        print(f"outcome: {answer.outcome}, passed: {answer.passed}")
        for check in answer.checks:
            print(f"  {'ok  ' if check.ok else 'FAIL'} {check.name}")
        for name, reason in answer.skipped:
            print(f"  skip {name}: {reason}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
