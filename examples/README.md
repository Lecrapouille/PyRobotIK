<!-- SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial -->

# Examples

One runnable script per task, numbered from the simplest to the most advanced. Read them as short tutorials: the comments explain each step. A script "a" prints its results; its version "b" shows the same robot moving in 3D.

## Before you start

Build RobotIK, then install PyRobotIK and build its native part (see [Install](../README.md#-install)):

```bash
pip install -e .
python3 bindings/build.py
```

For the 3D versions, install matplotlib. For reinforcement learning, install numpy:

```bash
pip install matplotlib numpy
```

Run the commands below from the PyRobotIK folder. The scripts 01 to 05 find RobotIK and its scenarios by themselves, from the build that `bindings/build.py` linked with.

## The scripts

| Script | What it shows | Needs |
|--------|---------------|-------|
| [01a_drive_robot.py](01a_drive_robot.py) | Move the joints of a 6-axis arm, read where its tool is, compute the joint angles for a position | native part |
| [01b_drive_robot_3d.py](01b_drive_robot_3d.py) | The same in 3D: the tool goes to four points and draws its path | native part, matplotlib |
| [02a_plan_mission.py](02a_plan_mission.py) | Give a goal to the planner ("put the red cube in the box"), then check it | native part |
| [02b_plan_mission_3d.py](02b_plan_mission_3d.py) | The same in 3D: the arm picks the cube and places it in the box | native part, matplotlib |
| [03_play_scenarios.py](03_play_scenarios.py) | Play a scenario once, then 60 times (inputs × seeds), and save the report | `robotik-run` |
| [04_test_scenarios.py](04_test_scenarios.py) | The same scenarios as pytest tests | `robotik-run`, pytest |
| [05a_rl_random_search.py](05a_rl_random_search.py) | Learn joint targets on 128 copies of a scenario (reinforcement learning) | native part, numpy |
| [05b_rl_random_search_3d.py](05b_rl_random_search_3d.py) | The same, then the arm plays what it learnt, in 3D | native part, numpy, matplotlib |
| [06_desk_bridge.py](06_desk_bridge.py) | Connect your own simulator: a pretend simulator written as a `Backend` | `robotik-run` |
| [07_desk_session.py](07_desk_session.py) | The same simulator, but your program owns the simulation loop (`Session`) | `robotik-run` |

`03`, `04`, `06` and `07` have no 3D version: RobotIK plays their scenarios in another program (`robotik-run`), and the robot of `06` and `07` does not move.

## Run them

```bash
python3 examples/01a_drive_robot.py
python3 examples/01b_drive_robot_3d.py                    # opens a window with the animation
python3 examples/01b_drive_robot_3d.py --save arm.gif     # or writes the animation to a GIF file
python3 examples/02a_plan_mission.py
python3 examples/02b_plan_mission_3d.py
python3 examples/03_play_scenarios.py                     # writes check_in.report.json in the current folder
python3 -m pytest examples/04_test_scenarios.py
python3 examples/05a_rl_random_search.py
python3 examples/05b_rl_random_search_3d.py
```

Every "b" script takes `--save <file>.gif`. Without a display (SSH, CI), use it.

The scripts 06 and 07 take the paths of RobotIK files. `B` is the RobotIK build, `DESK` a test package of the RobotIK repository:

```bash
B=~/Robotik/build/linux-gcc-debug
DESK=~/Robotik/tests/Plugin/fixtures/scenarios_only
export ROBOTIK_BIN=$B/bin

python3 examples/06_desk_bridge.py $DESK/scenarios/desk_external.scenario.yaml
python3 examples/07_desk_session.py $B/bin/robotik-run $DESK/scenarios/desk_external.scenario.yaml
```

## Helpers

Two small modules, not examples: [_plugins.py](_plugins.py) goes to the folder of the plugin packages of RobotIK, where the paths of scenarios start; [_view3d.py](_view3d.py) draws an arm in 3D with matplotlib for the "b" scripts.

Tutorials that go with the examples: [Drive a robot](../doc/tutorials/01-drive-a-robot.md), [A mission that plans](../doc/tutorials/04-a-mission-that-plans.md), [Reinforcement learning](../doc/tutorials/05-reinforcement-learning.md), [Your simulator](../doc/tutorials/06-your-simulator.md), [Own the loop](../doc/guides/own-the-loop.md).
