# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Play a scenario (`run`) or many runs (`Experiment`). Import the names from `pyrobotik`, not from this module."""

from __future__ import annotations

import itertools
import json
import os
import sys
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import _host, _native, _viewer
from ._report import Report, Result
from ._simulation import Backend, Simulation

__all__ = ["Experiment", "run"]

#: The end of the name of an experiment file, and of a factory file (RobotIK: FileRole.hpp).
EXPERIMENT_SUFFIX = ".experiment.yaml"
FACTORY_SUFFIX = ".factory.yaml"

InputValues = _host.InputValue | Iterable[_host.InputValue]


def run(
    path: str | os.PathLike,
    *,
    seed: int | None = None,
    inputs: Mapping[str, _host.InputValue] | None = None,
    backend: Backend | None = None,
    executable: str | os.PathLike | None = None,
    verbose: bool = False,
    view: _viewer._Watch | None = None,
    cameras: bool = False,
) -> Result:
    """Play a scenario once and return its result.

    Without `backend`, RobotIK simulates everything, without a window unless `view` is given. When the native part
    is built (`python3 bindings/build.py`) and `executable` is not given, the run happens in this process, as
    robotik-run would play it: no other program, no temporary file. Else robotik-run plays it. In this process, a
    plugin that crashes stops Python too: give `executable` to keep the run in its own program.

    With `backend`, your simulator owns the physics and the time, and RobotIK plays the story and judges the
    assertions (see `Simulation`).

    A failed assertion is not an error: the result says it (`passed`, `failures`). An error is a run that could not
    be played.

    Example:
        >>> import pyrobotik as rk
        >>> result = rk.run("HelloWorld/scenarios/reach.scenario.yaml")
        >>> result.passed
        True
        >>> rk.run("HelloWorld/scenarios/reach.scenario.yaml", seed=3).seed
        3

    Args:
        path: A scenario file (`x.scenario.yaml`, or `x.rl.yaml`) of a RobotIK package: a folder with a
            `plugin.yaml` that lists it.
        seed: The seed of the random draws; None takes the seed of the scenario file. The same seed and the same
            inputs play the same run again.
        inputs: The value of some inputs of the scenario, by name (`{"host": "Durand", "arrival": 600}`); the others
            take their default. A boolean is written `true` or `false`.
        backend: Your simulator, for a scenario whose physics is `backend: external`.
        executable: The path of robotik-run; None looks in the folder of ROBOTIK_BIN, then on the PATH.
        verbose: Print the trace of the run (what each skill and the story do); with robotik-run, its report too.
        view: Shows the run in 3D: an `rk.Window` (a window, drawn during the run) or an `rk.Offscreen`. Needs the
            native part; not with `backend` nor `executable`. The view only watches: the run is the same with and
            without it.
        cameras: True renders the pictures of the robot cameras with OpenGL, as robotik-sim does, so the perception
            of the scenario sees them; the run can then differ from robotik-run. False (the default): the cameras
            get no picture, as in robotik-run. Needs the native part and a GPU; not with `backend` nor `executable`.

    Returns:
        The result of the run.

    Raises:
        ValueError: `path` is an experiment or a factory: use `Experiment`; `view` or `cameras` is given with
            `backend` or `executable`; `view` has a grid of more than one tile.
        RobotikError: robotik-run is not found, the scenario or an input value does not load (the message of RobotIK
            says why), or robotik-run crashed; `cameras` is True and this computer has no GPU.
    """
    _refuse_experiment(path, "run() plays one scenario: use Experiment(path).run() for an experiment")
    if (view is not None or cameras) and (backend is not None or executable is not None):
        what = "a view shows" if view is not None else "cameras render in"
        raise ValueError(f"{what} a run that RobotIK simulates in this process: no backend, no executable")
    if backend is not None:
        report = Simulation(path, backend, seed=seed, inputs=inputs, executable=executable, verbose=verbose).run()
    elif executable is None and (view is not None or cameras or _native.available()):
        report = _play_here(path, seed, inputs, verbose, view, cameras)
    else:
        report = _host.play(path, seed=seed, inputs=inputs, executable=executable, verbose=verbose)
    if len(report) != 1:
        raise _host.RobotikError(f"{os.fspath(path)}: robotik-run played {len(report)} runs, not one")
    return report[0]


def _play_here(
    path: str | os.PathLike,
    seed: int | None,
    inputs: Mapping[str, _host.InputValue] | None,
    verbose: bool,
    view: _viewer._Watch | None,
    cameras: bool = False,
) -> Report:
    """Play a scenario in this process (rk_run of librobotik-c) and read its report."""
    lines = []
    for name, value in (inputs or {}).items():
        line = f"{name}={_host.text(value)}"
        if "\n" in line:
            raise ValueError(f"input {name!r}: a name or a value on one line")
        lines.append(line)
    library = _native.library()
    maker, _kept, eyes = _viewer.eyes_maker(view, cameras)
    # An exception of the view (KeyboardInterrupt: the user closed it) cannot cross the C++ of rk_run: keep it, stop
    # the run, and raise it when rk_run returns.
    raised: list[BaseException] = []

    def follow(now: float, scene: Any, _user: Any) -> int:
        try:
            view._follow(now, scene)  # type: ignore[union-attr]
        except BaseException as error:  # noqa: BLE001
            raised.append(error)
            return 1
        return 0

    stepped = _native.STEPPED(follow) if view is not None else _native.STEPPED()
    if verbose:
        sys.stdout.flush()
    try:
        text = library.rk_run(os.fspath(path).encode(), -1 if seed is None else int(seed),
                              "\n".join(lines).encode(), None, _native.plugins_folder(), int(verbose), maker,
                              stepped, None)
    finally:
        # The run and the scene of the view are closed: the view waits for the next object.
        _viewer.abandon(view)
        if eyes is not None:
            eyes.close()
    if raised:
        raise raised[0]
    if text is None:
        message = _native.error()
        error = _host.ConstraintError if _host.CONSTRAINT_MESSAGE in message else _host.RobotikError
        raise error(message if os.fspath(path) in message else f"{os.fspath(path)}: {message}")
    return Report.from_json(json.loads(text))


class Experiment:
    """Play many runs and gather their results in a `Report`.

    Two ways to give the runs:

    - an experiment file (`x.experiment.yaml`) of RobotIK lists its cases and its seeds (RobotIK:
      doc/reference/experiment-file.md);
    - a scenario file and, in Python, the values to try: every combination of `inputs`, with every seed of
      `seeds`.

    Example:
        >>> report = Experiment("HelloWorld/experiments/hello.experiment.yaml").run()
        >>> report.passed, len(report)
        (True, 6)
        >>> sweep = Experiment("HelloWorld/scenarios/reach.scenario.yaml", seeds=range(3))
        >>> len(sweep), sweep.run().passed
        (3, True)

    A scenario with inputs, 2 hosts x 3 arrival times x 10 seeds = 60 runs:

        Experiment("Reception/scenarios/check_in.scenario.yaml",
                   inputs={"host": ["Martin", "Durand"], "arrival": [-600, 0, 600]},
                   seeds=range(10))

    Args:
        path: An experiment file, or a scenario file.
        seeds: For a scenario: the seeds to play each combination with; None plays it with the seed of the file.
        inputs: For a scenario: the values to try for each input, by name. A list (or a range, a tuple) gives the
            values to try; a single value is used in every run.
        backend: Your simulator, for scenarios whose physics is `backend: external` (see `Simulation`).
        executable: The path of robotik-run; None looks in the folder of ROBOTIK_BIN, then on the PATH.
        verbose: Print what robotik-run prints. The runs are then played one at a time, so that the output of a run
            is not mixed with another.
        jobs: How many runs are played at the same time; None (the default): one per core of the computer; 1: one
            after the other. Each run is its own simulation, so the report is the same, in the same order. The runs
            of a scenario play in threads of this process (or in as many robotik-run), those of an experiment file
            in robotik-run (`--jobs`). With `backend`, one run at a time: your simulator plays one run.

    Raises:
        ValueError: `seeds` or `inputs` are given with an experiment file (the file lists its runs), `path` is a
            factory, or `jobs` is not positive.
    """

    def __init__(
        self,
        path: str | os.PathLike,
        *,
        seeds: Iterable[int] | None = None,
        inputs: Mapping[str, InputValues] | None = None,
        backend: Backend | None = None,
        executable: str | os.PathLike | None = None,
        verbose: bool = False,
        jobs: int | None = None,
    ):
        if jobs is not None and int(jobs) < 1:
            raise ValueError(f"jobs={jobs}: at least 1 run at a time, or None for one per core")
        if Path(path).name.endswith(FACTORY_SUFFIX):
            raise ValueError(f"{os.fspath(path)}: a factory has no report yet: play it with robotik-run")
        self.path = path
        self.is_file = Path(path).name.endswith(EXPERIMENT_SUFFIX)
        if self.is_file and (seeds is not None or inputs is not None):
            raise ValueError(
                f"{os.fspath(path)}: an experiment file lists its runs: give seeds and inputs to a scenario, or "
                "change the experiment file"
            )
        self.seeds: list[int | None] = [None] if seeds is None else [int(seed) for seed in seeds]
        self.inputs = {name: _values(value) for name, value in (inputs or {}).items()}
        self.backend = backend
        self.executable = executable
        self.verbose = verbose
        #: How many runs are played at the same time (None: one per core).
        self.jobs = jobs

    def combinations(self) -> list[dict[str, _host.InputValue]]:
        """The values of the inputs of each run, in the order they are played (each one with every seed)."""
        names = list(self.inputs)
        return [dict(zip(names, values)) for values in itertools.product(*self.inputs.values())]

    def __len__(self) -> int:
        """How many runs a scenario plays. An experiment file counts its own runs: ask `len(report)`.

        Raises:
            TypeError: The experiment is a file.
        """
        if self.is_file:
            raise TypeError("an experiment file counts its own runs: run() it and take len() of its report")
        return len(self.combinations()) * len(self.seeds)

    def run(self) -> Report:
        """Play every run and return their report.

        A failed run does not stop the others. A combination of inputs that breaks a constraint of the scenario is
        not played: `Report.skipped` lists it.

        Raises:
            RobotikError: robotik-run is not found, a file or an input value does not load, or robotik-run crashed.
        """
        common = {"executable": self.executable, "verbose": self.verbose}
        jobs = 1 if self.backend is not None or self.verbose else (self.jobs or os.cpu_count() or 1)
        if self.is_file:
            if self.backend is not None:
                return Simulation(self.path, self.backend, **common).run()
            return _host.play(self.path, jobs=jobs, **common)
        combinations = self.combinations()
        planned = [(values, seed) for values in combinations for seed in self.seeds]

        def play(job: tuple[dict[str, _host.InputValue], int | None]) -> Result | _host.ConstraintError:
            # A combination that breaks a constraint is not an error: it is skipped (with every seed).
            try:
                return run(self.path, seed=job[1], inputs=job[0], backend=self.backend, **common)
            except _host.ConstraintError as refused:
                return refused

        if jobs == 1 or len(planned) <= 1:
            played = [play(job) for job in planned]
        else:
            # rk_run (or robotik-run) does not hold the GIL while it plays: the threads play at the same time.
            with ThreadPoolExecutor(max_workers=min(jobs, len(planned))) as pool:
                played = list(pool.map(play, planned))
        results: list[Result] = []
        skipped: list[dict[str, str]] = []
        for k, values in enumerate(combinations):
            outcomes = played[k * len(self.seeds):(k + 1) * len(self.seeds)]
            if any(isinstance(outcome, _host.ConstraintError) for outcome in outcomes):
                skipped.append({name: _host.text(value) for name, value in values.items()})
            else:
                results.extend(outcomes)
        name = results[0].scenario if results else Path(self.path).name
        return Report(name, results, skipped)

    def __repr__(self) -> str:
        return f"Experiment({os.fspath(self.path)!r})"


def _values(value: InputValues) -> list[_host.InputValue]:
    """The values to try for one input: a list, a tuple or a range is a choice of values; anything else is one value."""
    if isinstance(value, (str, bytes, bool, int, float)):
        return [value]
    return list(value)


def _refuse_experiment(path: str | os.PathLike, why: str) -> None:
    name = Path(path).name
    if name.endswith(EXPERIMENT_SUFFIX) or name.endswith(FACTORY_SUFFIX):
        raise ValueError(f"{os.fspath(path)}: {why}")
