# 💡 What PyRobotIK does

[⏫ Concepts](README.md)

Think of a driving test. The examiner does not drive: they set the route, watch, and write a verdict on a form. RobotIK is the examiner of a robot. A scenario file is the route and the form: where the robot starts, what happens around it, and the assertions that must hold. PyRobotIK is how a Python program books the test and reads the form.

## 🧩 Who does what

[RobotIK](https://github.com/Lecrapouille/Robotik) is a C++ library and a set of programs. It simulates the robot (with the MuJoCo physics engine), runs its mission (skills, behavior trees, a planner), moves the people of the story, and judges the assertions. Its files are YAML: a **world** says what exists, a **scenario** says what happens and what is judged, an **experiment** lists the runs to compare ([Worlds, scenarios and experiments](https://github.com/Lecrapouille/Robotik/blob/master/doc/concepts/02-worlds-scenarios-experiments.md) in RobotIK).

PyRobotIK starts the programs of RobotIK, gives them the file, the seed and the inputs, and reads the verdict back as Python objects. It adds no robotics of its own. Everything a run does is in the files and in the C++ of their package, so a run played from Python, from the command line (`robotik-run`) or in the 3D window (`robotik-sim`) is the same run.

```mermaid
flowchart LR
    you["Your Python program"]
    subgraph pyrobotik["PyRobotIK"]
        run["run(), Experiment"]
        sim["Simulation + your Backend"]
        session["external.Session"]
    end
    subgraph robotik["RobotIK"]
        cli["robotik-run"]
        ext["robotik-run --external"]
    end
    files[("scenario, world,<br/>experiment files")]
    you --> run & sim
    sim --> session
    run -- "command line,<br/>JSON report" --> cli
    session -- "JSON-RPC over TCP" --> ext
    cli & ext --> files
```

## 🎚 Two ways to play a scenario

In the first way, RobotIK simulates everything: the robot, the objects, the physics, the time. `rk.run` and `rk.Experiment` start `robotik-run`, wait for the end, and read its JSON report. A run takes from a fraction of a second to a few seconds: the simulation runs as fast as the computer can.

In the second way, your simulator owns the physics and the time, and RobotIK plays only the story and the assertions. `rk.run(..., backend=...)` and `rk.Simulation` start `robotik-run --external`, then send each step of your simulator and apply each answer. [Another simulator](02-another-simulator.md) explains this case.

## 📐 Three levels

PyRobotIK has three levels of detail. Use the highest one that does what you need.

| Level | Names | You write… |
|-------|-------|------------|
| a call | `run`, `Experiment`, `Result`, `Report` | one line per run or per family of runs |
| a backend | `Backend`, `Snapshot`, `Simulation` | three methods for your simulator; PyRobotIK runs the loop |
| a session | `pyrobotik.external.Session` | the loop: each reset, each step, each answer |

Import everything from `pyrobotik`, and the session from `pyrobotik.external`. The modules whose name starts with `_` can change without notice.

## 🤔 Why programs, and not a binding of the C++

A Python binding would call the C++ of RobotIK in the same process. PyRobotIK starts the programs of RobotIK instead, for three reasons. The command line and the JSON report of `robotik-run` already exist and are tested: PyRobotIK adds no second way to load a scenario. A crash of the C++ stops `robotik-run`, not your Python program, and the error names the signal. And PyRobotIK installs with no compiler: pure Python, no dependency.

The cost: each run starts a process, about 40 ms for a small scenario, and Python sees the run only at its end (or at each step, with a backend). Python cannot read a joint or a camera image in the middle of a run that RobotIK simulates.

## 🚧 Not there yet

These parts are planned, not available:

- a native binding, to drive one robot from Python: its joints, forward and inverse kinematics, its sensors;
- a cell of several robots and objects built in Python;
- missions and skills written in Python;
- reinforcement learning environments (Gymnasium), with the pool of parallel environments of RobotIK;
- scenarios written in Python and saved as YAML.

Until then, these parts are C++ and YAML in RobotIK: its [tutorials](https://github.com/Lecrapouille/Robotik/blob/master/doc/tutorials/README.md) teach them.

## 🔗 See also

- [Another simulator](02-another-simulator.md)
- [Glossary](../reference/glossary.md)
