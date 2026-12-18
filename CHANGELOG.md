# Changelog

## 0.2.0

### Added

- `pyrobotik.run(path, seed=, inputs=, backend=)` plays a scenario and returns a `Result`: its verdict, the `Check` of each assertion, its metrics, its story.
- `pyrobotik.Experiment` plays an experiment file, or every combination of the inputs and seeds of a scenario, and returns a `Report`. A combination that a constraint of the scenario refuses goes to `Report.skipped`.
- `Report.save` and `Report.load` read and write the JSON report of `robotik-run --report`.
- `pyrobotik.Backend`, `Snapshot` and `Simulation` play a scenario with another simulator: write three methods, PyRobotIK runs the loop.
- `RobotikError`; `ExternalError` derives from it.
- The programs of RobotIK are found in the folder of the environment variable `ROBOTIK_BIN`, then on the `PATH`. `Session.launch` uses the same search.
- `Session.launch(..., quiet=True)` hides what the host prints and quotes its error messages in the `ExternalError`.
- `Check` has `value`, `expected`, `passed` and `failed`. `Actor.position` holds floats.
- The documentation is sorted as tutorials, guides, concepts and reference (doc/README.md).

### Breaking

- `pyrobotik.external.Pose.message()` is removed. It wrote a pose as the JSON-RPC protocol does, which is a detail of `Session`: give a `Pose` to `Session.reset` and `Session.step`, they write it.

## 0.1.0

- `pyrobotik.external`: `Session` plays a scenario or the runs of an experiment with another simulator (JSON-RPC 2.0 over TCP).
