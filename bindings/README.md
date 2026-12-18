<!-- SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial -->

# bindings: the native part of PyRobotIK

RobotIK is a C++ library. Python cannot call C++ classes directly. This folder holds the small bridge between them: a C library that Python loads, and the script that compiles it.

| File | What it does |
|------|--------------|
| [robotik_c.cpp](robotik_c.cpp) | A C interface over RobotIK, 31 functions named `rk_*` |
| [build.py](build.py) | Compiles `robotik_c.cpp` into `pyrobotik/_robotik_c.so`, linked with the libraries of RobotIK |

## Who uses it

`Robot`, `Mission` and `rl.VectorEnv` run RobotIK inside the Python process, through this library. `run`, `Experiment` and `Simulation` do not need it: they start the programs of RobotIK (`robotik-run`, `robotik-sim`) and read their reports.

```mermaid
flowchart LR
    user["your Python program"] --> facade["pyrobotik: Robot, Mission, rl"]
    facade -- ctypes --> lib["_robotik_c.so (robotik_c.cpp)"]
    lib --> robotik["RobotIK: StandaloneRobot, StandaloneSimulation, EnvironmentPool"]
```

## Build it

```bash
python3 bindings/build.py                      # RobotIK in ../Robotik
python3 bindings/build.py --robotik ~/Robotik  # RobotIK in another folder
```

Build it again each time you build RobotIK. If you forget, `import pyrobotik` still works, but `Robot(...)` tells you to build again: a library compiled against an older RobotIK could crash.

`build.py` needs `g++` and a built RobotIK. It reads the compiler flags of RobotIK from its `compile_commands.json`, so the two are compiled the same way. It also writes `pyrobotik/_robotik_c.json`, which records the RobotIK build: PyRobotIK finds the programs, the plugin packages and the data of RobotIK there, without `ROBOTIK_BIN`.

## Not a one-to-one copy of the C++ classes

`robotik_c.cpp` does not copy each C++ class into Python. It uses only three classes of RobotIK, made for this purpose (the façades):

- `StandaloneRobot`: one robot, its joints, forward and inverse kinematics. Used by `Robot`.
- `StandaloneSimulation`: one scenario that Python steps, and its PDDL planner. Used by `Mission`.
- `EnvironmentPool`: many copies of a scenario, stepped in C++ threads. Used by `rl.VectorEnv`.

The C functions exchange only simple values: numbers, arrays of `double`, text (sometimes JSON), and opaque handles (`void*`). The Python classes (`pyrobotik/_robot.py`, `_mission.py`, `rl.py`) give these functions a comfortable shape: properties, names instead of indexes, exceptions.

Why C and `ctypes`, not pybind11 or a Python extension:

- One `.so` works with every Python 3.10+: it does not include the headers of Python.
- When RobotIK changes its C++ classes, only this file changes; the Python API stays the same.
- No C++ exception crosses into Python. A function that fails returns a negative number or `NULL`; `rk_last_error()` gives the message, and Python raises `RobotikError` with it.

## Add a function

1. Add an `RK_API` function to `robotik_c.cpp`. Wrap its body in `guarded(...)`, so an exception becomes an error code.
2. Declare its arguments and its result in `pyrobotik/_native.py` (the table of signatures).
3. Call it from the Python class, then add a test (skill `pyrobotik-api`).
