# 💡 What PyRobotIK does

[⏫ Concepts](README.md)

Think of a driving test. The examiner does not drive: they set the route, watch, and write a verdict on a form. RobotIK is the examiner of a robot. A scenario file is the route and the form: where the robot starts, what happens around it, and the assertions that must hold. PyRobotIK is how a Python program books the test and reads the form.

## 🧩 Who does what

[RobotIK](https://github.com/Lecrapouille/Robotik) is a C++ library and a set of programs. It simulates the robot (with the MuJoCo physics engine), runs its mission (skills, behavior trees, a planner), moves the people of the story, and judges the assertions. Its files are YAML: a **world** says what exists, a **scenario** says what happens and what is judged, an **experiment** lists the runs to compare ([Worlds, scenarios and experiments](https://github.com/Lecrapouille/Robotik/blob/master/doc/concepts/02-worlds-scenarios-experiments.md) in RobotIK).

PyRobotIK reaches RobotIK in two ways. Its **native part**, the C interface of RobotIK (`librobotik-c.so`, `bindings/c/robotik_c.h` in RobotIK), runs RobotIK inside your Python program: `Robot`, `Mission`, `rl` and `run`. Its **process part** starts the programs of RobotIK and reads their reports: `Experiment` of an experiment file, `Simulation`, and `run` when the native part is not built. PyRobotIK adds no robotics of its own: the physics, the kinematics, the planner and the judge are those of RobotIK. A scenario played from Python, from the command line (`robotik-run`) or in the 3D window (`robotik-sim`) is the same run.

```mermaid
flowchart LR
    you["Your Python program"]
    subgraph pyrobotik["PyRobotIK"]
        native["Robot, Mission, rl, run()"]
        run["Experiment"]
        sim["Simulation + your Backend"]
        session["external.Session"]
    end
    subgraph robotik["RobotIK"]
        libs["libraries<br/>(in your process)"]
        cli["robotik-run"]
        ext["robotik-run --external"]
    end
    files[("scenario, world,<br/>experiment files")]
    you --> native & run & sim
    sim --> session
    native -- "C calls" --> libs
    run -- "command line,<br/>JSON report" --> cli
    session -- "JSON-RPC over TCP" --> ext
    libs & cli & ext --> files
```

## 🎚 Inside your program, or in a program of RobotIK

With the native part, RobotIK runs in your process, and the simulation advances only when you call `step` or `run`. Between two steps, Python reads and changes anything: a joint, a pose, the value of a condition, the goal of the planner. This is the way to write a controller, to explore kinematics, to follow a mission, and to train a policy, where a step must cost microseconds. `rl.VectorEnv` steps many copies of a scenario in the C++ threads of RobotIK, with one call from Python per step.

`rk.run` plays the whole scenario in one call. With the native part, it runs in your process with the loop of `robotik-run` (`playRun` in RobotIK), and gives the same result: no other program, no temporary file. With the process part, a program of RobotIK plays the whole scenario. `rk.Experiment` of an experiment file, and `rk.run(..., executable=...)`, start `robotik-run`, wait for the end, and read its JSON report: a crash of the C++ stops `robotik-run`, not your Python program. This is the way to test: one line per run, a report you can save and compare. `rk.run(..., backend=...)` and `rk.Simulation` start `robotik-run --external`, to play a scenario in your own simulator, where your simulator owns the physics and the time. [Another simulator](02-another-simulator.md) explains this case.

## 📐 Levels

Use the highest level that does what you need.

| Level | Names | You write… |
|-------|-------|------------|
| a call | `run`, `Experiment`, `Result`, `Report` | one line per run or per family of runs |
| a robot | `Robot`, `Joints`, `Joint` | targets, steps, `fk`, `ik`: one robot alone, no scenario |
| a mission | `Mission`, `RobotView` | a scenario in your program: goals, questions, steps, the verdict |
| learning | `rl.VectorEnv`, `rl.Environment` | the policy: actions in, observations and rewards out |
| a backend | `Backend`, `Snapshot`, `Simulation` | three methods for your simulator; PyRobotIK runs the loop |
| a session | `pyrobotik.external.Session` | the loop: each reset, each step, each answer |

Import everything from `pyrobotik`, and the session from `pyrobotik.external`. The modules whose name starts with `_` can change without notice.

## 🤔 Why a C library and ctypes

The native part is the C interface of RobotIK (`librobotik-c.so`, built by RobotIK), loaded with `ctypes`, which comes with Python. It needs no Python headers, no binding generator and no compiler on the Python side: only a build of RobotIK. Rust, Julia or C# can call the same library. The arrays of `rl.VectorEnv` are numpy views on the memory of RobotIK, with no copy.

The cost: PyRobotIK and RobotIK must agree on the version of the C interface; PyRobotIK checks it when it loads the library and refuses another version instead of crashing. And an error in the C++ stops your Python program: test a new scenario with `rk.run` first.

## 🚧 Not there yet

These parts are planned, not available:

- the sensors (camera, lidar) and actuators (gripper, vacuum) of a `Robot` in Python;
- a cell of several robots and objects built in Python;
- skills written in Python, and the inputs of a scenario given to `Mission.load`;
- several goals in a row in one run of a `Mission` (today: one `achieve`, then `reset`);
- `achieve` with a behavior tree: it needs a scenario whose controller is a PDDL planner;
- an adapter for the vector environments of Stable-Baselines3;
- scenarios written in Python and saved as YAML.

Until then, these parts are C++ and YAML in RobotIK: its [tutorials](https://github.com/Lecrapouille/Robotik/blob/master/doc/tutorials/README.md) teach them.

## 🔗 See also

- [Another simulator](02-another-simulator.md)
- [Glossary](../reference/glossary.md)
