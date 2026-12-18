# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""What a run of RobotIK tells: the verdict of each assertion, the result of a run, the report of several runs.

The classes read the JSON report that `robotik-run --report` writes (RobotIK: `RunReport.cpp`, `writeJson`). Import
them from `pyrobotik`, not from this module.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, overload

__all__ = ["Check", "Report", "Result"]

PASS = "PASS"
FAIL = "FAIL"


@dataclass(frozen=True)
class Check:
    """The verdict of one assertion of a scenario.

    An assertion is a condition the scenario file asks RobotIK to judge, as `(< reach.error 0.02)`. RobotIK gives
    each one a verdict: `"PENDING"` while the run cannot tell yet, then `"PASS"`, `"FAIL"`, or `"N/A"` when the
    assertion did not apply to this run.

    Attributes:
        name: The text of the assertion in the scenario file, or the name it was given there.
        phase: When it is judged: `"end"`, `"always"`, `"within"`, `"eventually"`, `"at"`, `"sequence"`.
        verdict: `"PENDING"`, `"PASS"`, `"FAIL"` or `"N/A"`.
        ok: Whether the condition looks good now. For a `"PENDING"` verdict, it tells which way the run goes.
        detail: The value that decided, as RobotIK writes it: `"reach.error = 0.019558"`.
        time: When the verdict was given (s since the start of the run).
        value: The value of the condition when it was judged; None when RobotIK did not send it.
        expected: What the value had to be, as text: `"< 0.02"`; empty when RobotIK did not send it.
    """

    name: str
    phase: str
    verdict: str
    ok: bool
    detail: str
    time: float
    value: float | None = None
    expected: str = ""

    @property
    def passed(self) -> bool:
        """True when the verdict is `"PASS"`."""
        return self.verdict == PASS

    @property
    def failed(self) -> bool:
        """True when the verdict is `"FAIL"`."""
        return self.verdict == FAIL

    def __str__(self) -> str:
        return f"[{self.verdict}] {self.name}  ({self.detail})"


@dataclass(frozen=True, repr=False)
class Result:
    """The result of one run: one play of a scenario, with one seed and one value for each input.

    `passed` is the answer most programs need. When it is False, `failures` lists the assertions that failed and
    `error` tells a run that could not be played at all.

    Example:
        >>> import pyrobotik as rk
        >>> result = rk.run("HelloWorld/scenarios/reach.scenario.yaml")
        >>> result.passed
        True
        >>> result.outcome, result.time
        ('controller succeeded', 0.27)
        >>> result.metrics["time"]
        0.27

    Attributes:
        scenario: The id of the scenario that was played.
        case: The id of the case in the experiment; `"default"` for a scenario played alone.
        seed: The seed of the random draws of the run. The same seed and the same inputs play the same run again.
        inputs: The value of each input of the scenario, as text, defaults included.
        passed: True when every assertion passed.
        outcome: Why the run ended: `"controller succeeded"`, `"timeout"`, `"stop condition"`...
        time: When the run ended (s of simulated time).
        checks: The verdict of each assertion, in the order of the scenario file.
        metrics: The values RobotIK measured at the end, by name. None for a value that had no answer.
        story: What the people of the story did, line by line; empty without a story.
        error: Why the run could not be played; empty when it was played.
        raw: The run as `robotik-run` wrote it in its JSON report, for the fields this class does not name
            (`perception`, `physics`, `planner`...).
    """

    scenario: str
    case: str
    seed: int
    inputs: dict[str, str]
    passed: bool
    outcome: str
    time: float
    checks: list[Check] = field(default_factory=list)
    metrics: dict[str, float | None] = field(default_factory=dict)
    story: list[str] = field(default_factory=list)
    error: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def failures(self) -> list[Check]:
        """The assertions whose verdict is `"FAIL"`."""
        return [check for check in self.checks if check.failed]

    @classmethod
    def from_json(cls, record: dict[str, Any]) -> Result:
        """Read one run of the JSON report of `robotik-run` (one element of its `"runs"` list)."""
        return cls(
            scenario=record.get("scenario", ""),
            case=record.get("case", ""),
            seed=int(record.get("seed", 0)),
            inputs={str(k): str(v) for k, v in record.get("inputs", {}).items()},
            passed=bool(record.get("passed", False)),
            outcome=record.get("outcome", ""),
            time=float(record.get("time", 0.0)),
            checks=[
                Check(
                    name=c["name"],
                    phase=c.get("phase", ""),
                    verdict=c["verdict"],
                    ok=c["verdict"] != FAIL,
                    detail=c.get("detail", ""),
                    time=float(c.get("time", 0.0)),
                    value=c.get("value"),
                    expected=c.get("expected", ""),
                )
                for c in record.get("assertions", [])
            ],
            metrics=dict(record.get("metrics", {})),
            story=list(record.get("story", [])),
            error=record.get("error", ""),
            raw=record,
        )

    def __repr__(self) -> str:
        # Short, for the line of a failed `assert result.passed` in pytest.
        inputs = "".join(f", {k}={v!r}" for k, v in self.inputs.items())
        failed = f", failures={[c.name for c in self.failures]}" if self.failures else ""
        error = f", error={self.error!r}" if self.error else ""
        return (
            f"Result({self.scenario!r}, case={self.case!r}, seed={self.seed}{inputs}, "
            f"passed={self.passed}, outcome={self.outcome!r}{failed}{error})"
        )

    def __str__(self) -> str:
        head = f"[{'PASS' if self.passed else 'FAIL'}] {self.case} seed={self.seed}"
        head += "".join(f" {k}={v}" for k, v in self.inputs.items())
        if self.error:
            return f"{head} error: {self.error}"
        lines = [f"{head} {self.outcome} at {self.time:g} s"]
        lines += [f"    {check}" for check in self.failures]
        return "\n".join(lines)


@dataclass(frozen=True, repr=False)
class Report(Sequence[Result]):
    """The results of several runs: an experiment, or a scenario played with several seeds or inputs.

    A report is a list of `Result`: index it, loop over it, take its `len`. `passed` tells whether every run passed.
    `save` writes it in the format of `robotik-run --report`, so the RobotIK tools read it too.

    Example:
        >>> report = rk.Experiment("HelloWorld/experiments/hello.experiment.yaml").run()
        >>> report.passed, len(report)
        (True, 6)
        >>> [(result.case, result.seed) for result in report][:2]
        [('wave', 1), ('wave', 2)]
        >>> report.save("hello.json")

    Attributes:
        name: The id of the experiment, or of the scenario played several times.
        results: The result of each run, in the order they were played.
        skipped: The combinations of inputs that an `Experiment` did not play because they break a constraint of
            the scenario (its `constraints:`). They are not runs; `save` does not write them.
    """

    name: str
    results: list[Result] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """True when every run passed. A report without any run did not pass."""
        return bool(self.results) and all(result.passed for result in self.results)

    @property
    def failures(self) -> list[Result]:
        """The runs that did not pass."""
        return [result for result in self.results if not result.passed]

    @classmethod
    def from_json(cls, report: dict[str, Any]) -> Report:
        """Read the JSON report of `robotik-run`, already parsed."""
        return cls(report.get("experiment", ""), [Result.from_json(run) for run in report.get("runs", [])])

    @classmethod
    def load(cls, path: str | os.PathLike) -> Report:
        """Read a report that `save` or `robotik-run --report` wrote.

        Raises:
            OSError: The file cannot be read.
            json.JSONDecodeError: The file is not a JSON report.
        """
        with open(path, encoding="utf-8") as file:
            return cls.from_json(json.load(file))

    def to_json(self) -> dict[str, Any]:
        """The report in the format of `robotik-run --report`."""
        return {"experiment": self.name, "passed": self.passed, "runs": [result.raw for result in self.results]}

    def save(self, path: str | os.PathLike) -> None:
        """Write the report as JSON, in the format of `robotik-run --report`.

        `robotik-run x.experiment.yaml --only-failed <path>` reads it to play the failed runs again.
        """
        Path(path).write_text(json.dumps(self.to_json(), indent=2) + "\n", encoding="utf-8")

    @overload
    def __getitem__(self, index: int) -> Result: ...

    @overload
    def __getitem__(self, index: slice) -> list[Result]: ...

    def __getitem__(self, index: int | slice) -> Result | list[Result]:
        return self.results[index]

    def __len__(self) -> int:
        return len(self.results)

    def __iter__(self) -> Iterator[Result]:
        return iter(self.results)

    def __repr__(self) -> str:
        skipped = f", skipped={len(self.skipped)}" if self.skipped else ""
        return f"Report({self.name!r}, runs={len(self)}, passed={self.passed}, failures={len(self.failures)}{skipped})"

    def __str__(self) -> str:
        lines = [str(result) for result in self.results]
        count = len(self.skipped)
        skipped = f" ({count} combination{'s' if count > 1 else ''} skipped: a constraint refuses it)" if count else ""
        lines.append(f"{self.name}: {len(self) - len(self.failures)}/{len(self)} runs passed{skipped}")
        return "\n".join(lines)
