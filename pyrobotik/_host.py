# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Find the programs of RobotIK and play a file with robotik-run. Private: use `pyrobotik.run` and
`pyrobotik.Experiment`.

The contract with RobotIK is its command line (`apps/host/Headless.cpp`: `--seed`, `--input name=value`, `--report`,
`--trace`) and its exit codes: 0 when every run passed, 2 when a run failed, 1 when a file could not be loaded.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

from ._report import Report

#: The environment variable that names the folder of the RobotIK programs (`<RobotIK>/build/linux-gcc-debug/bin`).
BIN_VARIABLE = "ROBOTIK_BIN"
#: Written by bindings/build.py: the build of RobotIK that PyRobotIK uses.
BUILD_FILE = Path(__file__).resolve().parent / "_robotik_build.json"
#: Exit codes of robotik-run that ended normally: every run passed, or one failed.
PLAYED_EXIT_CODES = (0, 2)
#: How many lines of the error stream of a program an error message quotes.
QUOTED_LINES = 8

InputValue = str | int | float | bool


class RobotikError(RuntimeError):
    """RobotIK could not do what was asked: a program was not found, a file did not load, a host crashed.

    The message gives the cause and, when RobotIK wrote one, its own message. A run that is played and fails its
    assertions is not an error: its `Result.passed` is False.
    """


class ConstraintError(RobotikError):
    """The values of the inputs break a constraint of the scenario: this variant does not exist. Private: an
    `Experiment` skips such a combination; `run` gives it as a `RobotikError`."""


#: What RobotIK writes when the values of the inputs break a constraint (Scenario.cpp).
CONSTRAINT_MESSAGE = "break the constraint"


def find(program: str | os.PathLike, executable: str | os.PathLike | None = None) -> str:
    """The path of a RobotIK program (`robotik-run`, `robotik-sim`).

    Looked for in this order: `executable` when given (a path, or a name on the PATH); the folder that the
    environment variable ROBOTIK_BIN names; the PATH; the build of RobotIK that bindings/build.py used.

    Raises:
        RobotikError: The program is not found.
    """
    if executable is not None:
        found = shutil.which(str(executable))
        if found is None:
            raise RobotikError(f"{executable} not found: give the path of a RobotIK program")
        return found
    folder = os.environ.get(BIN_VARIABLE)
    if folder:
        found = shutil.which(str(program), path=folder)
        if found is None:
            raise RobotikError(f"{program} not found in {BIN_VARIABLE}={folder}: build RobotIK (make in its folder)")
        return found
    found = shutil.which(str(program)) or _built_with(str(program))
    if found is None:
        raise RobotikError(
            f"{program} not found: build RobotIK (make in its folder), then set {BIN_VARIABLE} to its folder of "
            f"programs (export {BIN_VARIABLE}=<RobotIK>/build/linux-gcc-debug/bin) or put it on the PATH"
        )
    return found


def _recorded_build() -> Path | None:
    """The RobotIK build that bindings/build.py recorded, if any."""
    return Path(json.loads(BUILD_FILE.read_text())["build"]) if BUILD_FILE.exists() else None


def _built_with(program: str) -> str | None:
    """The program in the RobotIK build that bindings/build.py recorded, if any."""
    build = _recorded_build()
    return None if build is None else shutil.which(program, path=str(build / "bin"))


def build_folder() -> Path | None:
    """The folder of the RobotIK build: the one bindings/build.py recorded, else the parent of ROBOTIK_BIN."""
    folder = os.environ.get(BIN_VARIABLE)
    return _recorded_build() or (Path(folder).resolve().parent if folder else None)


def scenario_file(path: str | os.PathLike) -> str:
    """The file that `path` names: from the current folder, else among the packages built with RobotIK.

    `"HelloWorld/scenarios/reach.scenario.yaml"` thus works from any folder. A file of the current folder wins. A
    path found nowhere is given back as it is: RobotIK says what is wrong with it.
    """
    given = os.fspath(path)
    build = build_folder()
    if build is None or os.path.exists(given):
        return given
    built = build / "lib" / "robotik" / "plugins" / given
    return str(built) if built.exists() else given


def text(value: InputValue) -> str:
    """An input value as RobotIK reads it on its command line: `true`/`false` for a boolean."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def arguments(seed: int | None, inputs: Mapping[str, InputValue] | None) -> list[str]:
    """The options of robotik-run for a seed and the values of inputs."""
    options: list[str] = []
    if seed is not None:
        options += ["--seed", str(int(seed))]
    for name, value in (inputs or {}).items():
        options += ["--input", f"{name}={text(value)}"]
    return options


def ended(program: str, code: int, messages: str = "") -> str:
    """How a program ended: the signal that killed it or its exit code, then the last lines it wrote."""
    if code < 0:
        try:
            how = f"crashed ({signal.Signals(-code).name})"
        except ValueError:
            how = f"crashed (signal {-code})"
    else:
        how = f"exited with code {code}"
    lines = [line for line in messages.splitlines() if line.strip()][-QUOTED_LINES:]
    return f"{Path(program).name} {how}" + (":\n" + "\n".join(lines) if lines else "")


def play(
    path: str | os.PathLike,
    *,
    seed: int | None = None,
    inputs: Mapping[str, InputValue] | None = None,
    executable: str | os.PathLike | None = None,
    verbose: bool = False,
    jobs: int = 1,
) -> Report:
    """Play a scenario or an experiment with robotik-run and read its report. `jobs`: the runs of an experiment
    played at the same time (0: one per core); with `verbose`, one at a time.

    Raises:
        RobotikError: robotik-run is not found, refused the file or the inputs, or crashed.
    """
    program = find("robotik-run", executable)
    with tempfile.TemporaryDirectory(prefix="pyrobotik-") as folder:
        report = Path(folder) / "report.json"
        command = [program, scenario_file(path), *arguments(seed, inputs), "--report", str(report)]
        if verbose:
            command.append("--trace")
        elif jobs != 1:
            command += ["--jobs", str(int(jobs))]
        quiet = None if verbose else subprocess.PIPE
        done = subprocess.run(command, stdout=None if verbose else subprocess.DEVNULL, stderr=quiet, text=True)
        if done.returncode not in PLAYED_EXIT_CODES or not report.exists():
            # RobotIK names the file in its message; without one, name it here.
            prefix = "" if (done.stderr or "").strip() else f"{os.fspath(path)}: "
            error = ConstraintError if CONSTRAINT_MESSAGE in (done.stderr or "") else RobotikError
            raise error(prefix + ended(program, done.returncode, done.stderr or ""))
        return Report.load(report)
