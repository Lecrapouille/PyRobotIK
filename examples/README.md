<!-- SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial -->

# Examples

One runnable script per task, numbered from the simplest to the most advanced. Read them as short tutorials: the comments explain each step. The scripts 01, 02, 03 and 05 print their results. With `--gui`, they also show the robot in a window of RobotIK, in real time; with `--plot`, a simpler view drawn by matplotlib, without OpenGL. The view only watches: the results are the same.

## Before you start

Build RobotIK, then install PyRobotIK and build its native part (see [Install](../README.md#-install)):

```bash
pip install -e .
python3 bindings/build.py
```

For reinforcement learning, install numpy:

```bash
pip install numpy
```

The window of `--gui` needs a screen and OpenGL 4.5; `bindings/build.py` builds it (`librobotik-viewer-c`). The view of `--plot` needs matplotlib (`pip install matplotlib`).

`pip install -e .` lets the scripts `import pyrobotik` from any folder: they change nothing to `sys.path`. The scripts 01 to 05 find RobotIK and its scenarios by themselves, from the build that `bindings/build.py` linked with. All numbers are in SI units: metres, radians, seconds.

## The scripts

| Script | What it shows | Needs |
|--------|---------------|-------|
| [01_drive_robot.py](01_drive_robot.py) | Move the joints of a 6-axis arm, read where its tool is, compute the joint angles for a position. `--gui`: watch the arm, the path of its tool and its target | native part |
| [02_plan_mission.py](02_plan_mission.py) | Give a goal to the planner ("put the red cube in the box"), then check it. `--gui`: watch the arm pick the cube | native part |
| [03_play_scenarios.py](03_play_scenarios.py) | Play a scenario to its end with `rk.run` (why not a `Mission`: see the script), then 60 times (inputs × seeds), and save the report. `--gui`: watch the first run | native part or `robotik-run` |
| [04_test_scenarios.py](04_test_scenarios.py) | The same scenarios as pytest tests, one test per seed | native part or `robotik-run`, pytest |
| [05_rl_random_search.py](05_rl_random_search.py) | Learn joint targets on 128 copies of a scenario (reinforcement learning). `--gui`: watch 16 copies learn side by side, then the arm play what it learnt | native part, numpy |
| [06_desk_bridge.py](06_desk_bridge.py) | Connect your own simulator: a pretend simulator written as a `Backend` | `robotik-run` |
| [07_desk_session.py](07_desk_session.py) | The same simulator, but your program owns the simulation loop (`Session`) | `robotik-run` |

`04`, `06` and `07` have no `--gui`: `04` is a test, and the robot of `06` and `07` lives in your simulator (it does not move).

## Run them

```bash
python3 examples/01_drive_robot.py
python3 examples/01_drive_robot.py --gui                  # the same, with a window of RobotIK and the path of the tool
python3 examples/01_drive_robot.py --plot                 # the same, drawn by matplotlib
python3 examples/02_plan_mission.py --gui
python3 examples/03_play_scenarios.py                     # writes check_in.report.json in the current folder
python3 examples/03_play_scenarios.py --gui               # the same, the first run in a window
python3 -m pytest examples/04_test_scenarios.py -v
python3 examples/05_rl_random_search.py --gui             # learns, then shows the arm
python3 examples/06_desk_bridge.py                        # plays desk_external with a pretend simulator
python3 examples/07_desk_session.py                       # the same, your program owns the loop
```

Without a display (SSH, CI), leave `--gui` and `--plot` out, or use `MPLBACKEND=Agg` with `--plot`. To take pictures without a screen, see [Watch a robot in 3D](../doc/guides/watch-in-3d.md).

The scripts 06 and 07 play `desk_external`, a test package of the RobotIK repository. They find it next to the RobotIK build; else set `ROBOTIK_DIR` to the repository. They also take other files: `B` is the RobotIK build, `DESK` the test package:

```bash
B=~/Robotik/build/linux-gcc-debug
DESK=~/Robotik/tests/Plugin/fixtures/scenarios_only
export ROBOTIK_BIN=$B/bin

python3 examples/06_desk_bridge.py $DESK/experiments/desk_external.experiment.yaml   # every run of the experiment
python3 examples/07_desk_session.py --executable $B/bin/robotik-sim                  # watch it in robotik-sim
```

## Helper

A small module, not an example: [_plugins.py](_plugins.py) finds the folder of the plugin packages of RobotIK; the scripts join it with the path of a scenario (`_plugins.folder() / "HelloWorld/scenarios/reach.scenario.yaml"`). It also finds the test package `desk_external` and `robotik-run` for 06 and 07.

Tutorials that go with the examples: [Drive a robot](../doc/tutorials/01-drive-a-robot.md), [A mission that plans](../doc/tutorials/04-a-mission-that-plans.md), [Reinforcement learning](../doc/tutorials/05-reinforcement-learning.md), [Your simulator](../doc/tutorials/06-your-simulator.md), [Own the loop](../doc/guides/own-the-loop.md).
