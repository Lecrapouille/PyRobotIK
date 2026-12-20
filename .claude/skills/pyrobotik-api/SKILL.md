---
name: pyrobotik-api
description: Design, change or extend the public Python API of PyRobotIK (pyrobotik/: run, Result, Report, Experiment, Simulation, Backend, external.Session, Robot, Mission, rl.VectorEnv; the C API is RobotIK src/capi/robotik_c.h), add a test, or plan the next level of ROADMAP.md (sensors, Cell, skills in Python). Use for any change under pyrobotik/ or tests/, and before removing or renaming anything public.
---

# PyRobotIK API

## Check the required information

Before making changes, check that the request and the available project sources
provide all information needed for the task. Read the relevant files first.
If required information is still missing or ambiguous, ask the user precise
questions and wait for their answers before making changes that depend on them.
Do not replace missing information with assumptions. Work that does not depend
on those answers can continue.

PyRobotIK = intent-level Python facade of RobotIK (C++, `../Robotik`). Not
a translation of the C++ classes. Users: students, researchers. Every main
feature shows in 3 lines. ROADMAP.md = target API (proposal); only part of
it exists.

## Layers

| Level | Module | Who | Talks to |
|-------|--------|-----|----------|
| facade | `pyrobotik` (`run`, `Experiment`, `Simulation`, `Backend`, `Snapshot`, `Result`, `Report`, `Check`, `Robot`, `Mission`, `rl`, `Window`, `Offscreen`, `Plot`) | everyone | the levels below |
| process | `_host.py` (find `robotik-run`, call it with `--report`) | private | `robotik-run` command line + JSON report; `run()` uses it only without the native part or with `executable=` (else `rk_run`, same JSON) |
| protocol | `pyrobotik.external` (`Session`, `Pose`, `Sentence`, `Run`, `Answer`, `Actor`) | bridge authors needing each step | `robotik-run --external` (JSON-RPC 2.0, RobotIK doc/reference/external-simulator.md) |
| native | `_robot.py`, `_mission.py`, `rl.py`, `_viewer.py`, `_plot.py` over `_native.py` (ctypes) | private loader; users import the facade | `librobotik-c.so` of RobotIK: `src/capi/robotik_c.h`, a C API (`rk_*`) over librobotik-rt/core/simulation; `librobotik-viewer-c.so` (`robotik_viewer_c.h`, `rkv_*`) for the view, loaded only when a view is opened |

Native part rules:
- The C API lives in RobotIK (`src/capi/`): a new `rk_*` function is
  added there first (`extern "C"`, opaque handles, body wrapped in
  `guarded(...)`: a C++ exception becomes `RK_ERROR` and
  `rk_last_error()`, never a crash), with a test in RobotIK
  `tests/CApi/`. A change of arguments or meaning raises
  `RK_API_VERSION` and `_native.API_VERSION`. ctypes, not nanobind: no Python
  headers on the target machines.
- Signatures in `_native._SIGNATURES`; check every status with
  `_native.check`. A wrong signature crashes Python: test each new call.
- `bindings/build.py` runs `make robotik-c` in RobotIK and records the
  build; `_native.library()` refuses a library of another
  `RK_API_VERSION`.
- `rk_robot_step` returns `RK_UNHEALTHY` (1) when the backend lost the
  robot: `Robot.step` raises with `rk_robot_health`'s reason.
- Errors of the user (unknown frame, condition that does not compile)
  raise; "no answer" (IK out of reach, unknown value now) returns None.
- `ROBOTIK_DATA` is set to `<build>/share/robotik/packs` (the asset
  resolver looks next to the executable, which is Python here);
  scenarios get `PluginSetup.plugins = <build>/lib/robotik/plugins`.

Users import from `pyrobotik` only (plus `pyrobotik.external` for the
protocol). Modules starting with `_` may change without notice. A name
public in `__all__` is a promise.

Contracts with RobotIK, check them in its sources before changing code:
- report JSON: `src/RobotIK/Simulation/Package/RunReport.cpp` `writeJson`;
- command line: `src/host/Headless.cpp` `usage`/`parse` (`--seed`,
  `--input n=v`, `--report`, `--trace`, `--external port`);
- exit codes: 0 all runs passed, 2 a run failed, 1 load error;
- verdicts: `PENDING`, `PASS`, `FAIL`, `N/A` (Assertions.cpp `toString`).

## Design rules (ROADMAP.md §14)

| Avoid | Prefer |
|-------|--------|
| `getX()` / `setX()` | property `x` / `x = value` |
| typed units (`Seconds(0.01)`) | bare float, SI (s, m, rad), unit in docstring |
| `Result<T>`, status codes | exceptions (`RobotikError` and subclasses) |
| `std::optional` | `None` |
| handles, ids | names (str) |
| builders, config objects | keyword arguments with defaults |
| manual loop | `run()` |
| mandatory inheritance | duck typing; a base class only to give defaults |
| one class per C++ struct | frozen dataclasses, dicts, tuples |

- Type hints on every public signature (`from __future__ import annotations`).
- Python >= 3.10, standard library only at runtime (numpy etc. optional,
  later, behind extras).
- Frozen dataclasses for values; `__repr__` short enough for a pytest
  failure line (`Result.__repr__`).
- Quiet by default: a library does not print; `verbose=True` passes the
  output of RobotIK through.
- One obvious way: do not add an alias or a second spelling.
- Time: `Session.step(time)` takes an absolute time since the reset;
  native `step(dt, count)` and `run(duration)` take durations. Never mix them.

## Line breaks

Never break a sentence over several lines in a Markdown file: one paragraph per line (skill `pyrobotik-docs`, "Line breaks").

## Breaking changes

Removing or renaming anything in `__all__`, a public method, an argument,
or changing a return type or meaning = breaking. Do it in its own commit:

- subject starts with `!`-marked type: `pyrobotik!: remove Pose.message`;
- body: what was removed, why, the replacement, a before/after snippet;
- footer: `BREAKING CHANGE: <one line>`;
- bump the minor version in pyproject.toml (0.x) and add the entry to
  CHANGELOG.md under "Breaking".

Never mix a breaking change with a feature in one commit.

## Commits

- Commit on master (no feature branch unless asked).
- No `Co-Authored-By:` trailer, no "Generated with" line: the author is
  the user.

## Tests

- `python3 -m pytest` (tests/): unit tests run without RobotIK; the
  integration tests find the RobotIK build through `ROBOTIK_BIN`, else
  `../Robotik/build/linux-gcc-debug/bin`, and are skipped without it.
- The historical script still runs:
  `python3 tests/test_external_session.py $B/bin/robotik-run $F/scenarios/desk_external.scenario.yaml $F/experiments/desk_external.experiment.yaml`
  (B, F: README.md).
- Every docstring `Example:` and every doc snippet has a test that runs
  the same code. Docstring examples are doctests, run by
  `tests/test_robotik.py` on `pyrobotik` and `pyrobotik.external`, from a
  folder that links `HelloWorld`, `Reception` and `scenarios_only`
  (`examples/` is on `sys.path` through `pythonpath` of pyproject.toml: `importlib.import_module("06_desk_bridge").Desk`; the examples are numbered, so a plain `import` does not work).
- A public name defined in a `_` module gets `__module__ = "pyrobotik"`
  in `__init__.py` (messages, `help()`, doctest discovery): add new ones
  to that loop.
- Documentation: skill `pyrobotik-docs`. YAML of scenarios: skill
  `robotik-scenario`.
