#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""A pretend simulator that plays the desk_external scenario of RobotIK, written as a Backend.

The pretend simulator has a robot that does not move. It says hello at 0.5 s;
its CheckIn skill succeeds at 2 s. RobotIK plays the visitor: she answers,
then walks to the desk. A real simulator moves its person where RobotIK puts
her: here, the script prints where she is every half second.

Without an argument it plays desk_external.scenario.yaml of the RobotIK repository (set ROBOTIK_DIR when it is not
next to this one). Give another scenario, or desk_external.experiment.yaml, as argument.
(needs robotik-run: set ROBOTIK_BIN to its folder, or put it on the PATH)
"""

import argparse

import _desk

import pyrobotik as rk

STEP = 0.05  # s: 20 steps per second are enough for people who walk


# A Backend is your simulator seen by RobotIK. RobotIK calls its three methods; you never call them yourself:
#   reset()   once at the start of each run,
#   advance() at each step: your simulator moves, and says what happened (poses, sentences, values),
#   apply()   after each step: RobotIK says where the people of the story are, and what they said.
# RobotIK plays the story (the visitor) and checks the assertions; your simulator owns the robot and the time.
class Desk(rk.Backend):
    """The pretend simulator: a robot at the origin that greets the visitor, then checks her in."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.time = 0.0

    def reset(self, run: rk.Run) -> rk.Snapshot:
        # Put the world back at its start. A real simulator reads run.inputs here.
        self.time = 0.0
        return rk.Snapshot(poses={"robot": rk.Pose((0.0, 0.0, 0.0))})

    def advance(self) -> rk.Snapshot:
        # Move the simulator by one step, and tell RobotIK what happened.
        self.time = round(self.time + STEP, 2)
        said = [rk.Sentence("robot", "hello", "Hello!", "visitor")] if self.time == 0.5 else []
        checked_in = 1.0 if self.time >= 2.0 else 0.0
        return rk.Snapshot(
            time=self.time,
            poses={"robot": rk.Pose((0.0, 0.0, 0.0))},
            values={"(skill_succeeded CheckIn)": checked_in},
            said=said,
        )

    def apply(self, answer: rk.Answer) -> None:
        # Move the people where RobotIK puts them. Here: print it.
        if not self.verbose:
            return
        for sentence in answer.said:
            print(f"{answer.time:6.2f} s  {sentence.speaker} says '{sentence.text}'")
        if round(answer.time / STEP) % 10 == 0:
            for actor in answer.actors.values():
                x, y, _ = actor.position
                print(f"{answer.time:6.2f} s  {actor.id} at ({x:5.2f}, {y:5.2f}), {actor.speed:.2f} m/s")


def main(path: str) -> None:
    # An Experiment plays a scenario, or every run of an experiment file, with this backend. It starts robotik-run
    # with --external and calls reset, advance and apply until each run ends. For one run: rk.run(path, backend=...).
    report = rk.Experiment(path, backend=Desk(verbose=True)).run()
    print(report)
    for result in report:
        for check in result.checks:
            print(f"  {check}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", help="a scenario or an experiment file; default: desk_external.scenario.yaml")
    options = parser.parse_args()
    main(options.path or _desk.scenario())
