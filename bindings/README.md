<!-- SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial -->

# bindings: where PyRobotIK finds RobotIK

RobotIK is a C++ library. Python cannot call C++ classes directly. RobotIK gives a C interface for other languages, `librobotik-c.so` (header `bindings/c/robotik_c.h` in RobotIK). PyRobotIK loads it with `ctypes`. This folder holds only the script that builds it and records where it is.

| File | What it does |
|------|--------------|
| [build.py](build.py) | Runs `make robotik-c` in RobotIK, then writes `pyrobotik/_robotik_build.json`: the RobotIK build that PyRobotIK uses |

## Who uses it

`Robot`, `Mission` and `rl.VectorEnv` run RobotIK inside the Python process, through `librobotik-c.so`. `run`, `Experiment` and `Simulation` do not need it: they start the programs of RobotIK (`robotik-run`, `robotik-sim`) and read their reports.

```mermaid
flowchart LR
    user["your Python program"] --> facade["pyrobotik: Robot, Mission, rl"]
    facade -- ctypes --> lib["librobotik-c.so (RobotIK bindings/c)"]
    lib --> robotik["RobotIK: StandaloneRobot, StandaloneSimulation, EnvironmentPool"]
```

## Build it

```bash
python3 bindings/build.py                      # RobotIK in ../Robotik
python3 bindings/build.py --robotik ~/Robotik  # RobotIK in another folder
python3 bindings/build.py --no-make --build ~/Robotik/build/linux-gcc-release  # only record a build
```

Run it once. `pyrobotik/_robotik_build.json` records the build. PyRobotIK finds the library, the programs, the plugin packages and the data of RobotIK there, without `ROBOTIK_BIN`. Without the file, PyRobotIK uses the parent folder of `ROBOTIK_BIN`.

The library and PyRobotIK must agree on the version of the C interface (`RK_API_VERSION` in `robotik_c.h`, `API_VERSION` in `pyrobotik/_native.py`). PyRobotIK checks it at the first call and refuses another version instead of crashing.

## Not a one-to-one copy of the C++ classes

The C interface does not copy each C++ class. It uses only three classes of RobotIK, made for this purpose (the façades):

- `StandaloneRobot`: one robot, its joints, forward and inverse kinematics. Used by `Robot`.
- `StandaloneSimulation`: one scenario that Python steps, and its PDDL planner. Used by `Mission`.
- `EnvironmentPool`: many copies of a scenario, stepped in C++ threads. Used by `rl.VectorEnv`.

The C functions exchange only simple values: numbers, arrays of `double`, text (sometimes JSON), and opaque handles. The Python classes (`pyrobotik/_robot.py`, `_mission.py`, `rl.py`) give these functions a comfortable shape: properties, names instead of indexes, exceptions.

Why C and `ctypes`, not pybind11 or a Python extension:

- One library works with every Python 3.10+: it does not include the headers of Python. Rust, Julia or C# can load the same library.
- When RobotIK changes its C++ classes, only the C interface changes inside RobotIK; the Python API stays the same.
- No C++ exception crosses into Python. A function that fails returns `RK_ERROR` (-1) or `NULL`; `rk_last_error()` gives the message, and Python raises `RobotikError` with it.

## Add a function

1. Add an `rk_*` function to `bindings/c/robotik_c.h` and `robotik_c.cpp` in RobotIK, with a test in `tests/CApi/`. Wrap its body in `guarded(...)`, so that an exception becomes an error code. If it changes an existing function, raise `RK_API_VERSION`.
2. Declare its arguments and its result in `pyrobotik/_native.py` (the table of signatures); raise `API_VERSION` with RobotIK.
3. Call it from the Python class, then add a test (skill `pyrobotik-api`).
