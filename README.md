<!-- SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial -->

# PyRobotIK

Use Python to control and test simulated robots with [RobotIK](https://github.com/Lecrapouille/Robotik).

## 🤖 What is it for?

Imagine a robot at a hotel reception desk. Does it greet each visitor? Does it stop when someone walks in front of it?

Testing every situation with a real robot takes time and costs money. Some situations can also be dangerous.

RobotIK creates a virtual world with a robot, people and objects. A *scenario* describes what happens and what the robot must do. RobotIK uses MuJoCo to simulate the physics. It then tells you if the robot did what you expected.

RobotIK is written in C++. With PyRobotIK, you can use Python to do the following tasks.

- Move a robot arm and calculate the position of its tool.
- Give the robot a goal, such as “Put the red cube in the box”. The robot plans the steps.
- Run the same scenario hundreds of times with different visitors or arrival times. See which runs passed or failed.
- Train a robot by trial and error (reinforcement learning). You can run 128 simulations at the same time.
- Connect RobotIK to another simulator, such as Gazebo or a game engine.

## 👀 A first look

This example simulates a robot arm with six joints. It sets a target angle for each joint and runs the simulation for two seconds.

The last line calculates the angles needed to place the tool 40 cm in front of the robot and 50 cm high.

```python
import pyrobotik as rk

robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")
robot.joints.targets = [0, 0.5, 0, 1, 0, 0]             # radians, one per joint
robot.run(2)                                            # 2 seconds of simulation
q = robot.ik("tool0", position=(0.4, 0, 0.5))           # joint angles for this position
```
You can run the complete example in [01a_drive_robot.py](examples/01a_drive_robot.py).

## 🚀 Install

On Linux, you need Python 3.10 or later and RobotIK.

1. Follow the [RobotIK instructions](https://github.com/Lecrapouille/Robotik) to compile RobotIK with `make`.
2. Install PyRobotIK with the commands below.

The last command uses `g++` to compile the C++ part of PyRobotIK (the native library). If RobotIK is in another folder, add `--robotik <folder>` to that command. The default folder is `../Robotik`.

```bash
git clone https://github.com/Lecrapouille/PyRobotik.git
cd PyRobotik
pip install -e .
python3 bindings/build.py
```
`bindings/build.py` builds the C interface of RobotIK (`librobotik-c.so`) and records where it is: it lets `Robot`, `Mission` and `rl` run RobotIK inside Python.

PyRobotIK normally finds the RobotIK programs automatically. If you only use `run` and `Experiment`, you can skip the native library. In that case, add the folder with the RobotIK programs to your `PATH` or set `ROBOTIK_BIN` as shown below.

```bash
export ROBOTIK_BIN=~/Robotik/build/linux-gcc-debug/bin
```
Start with the tutorial [Drive a robot](doc/tutorials/01-drive-a-robot.md).

## 🧭 What you can do

Each section has a complete script in [examples/](examples/) and a tutorial in the [documentation](doc/README.md).

### 1. Drive a robot

You can set a target for each joint and read its current position.

If you know the joint angles, you can calculate the tool position (forward kinematics). If you know the desired tool position, you can calculate the joint angles (inverse kinematics).

[Tutorial](doc/tutorials/01-drive-a-robot.md) · [01a_drive_robot.py](examples/01a_drive_robot.py) · [01b_drive_robot_3d.py](examples/01b_drive_robot_3d.py) (watch the arm move in 3D)

```python
robot.joints["joint2"].target = 0.3
robot.step()                               # 10 ms
print(robot.fk("tool0").position)          # where the tool is, in metres
```
### 2. Give a robot a goal

Load a scenario and give the robot a goal. The planner calculates the steps to reach the goal. During the simulation, you can ask if the cube is inside the box.

[Tutorial](doc/tutorials/04-a-mission-that-plans.md) · [02a_plan_mission.py](examples/02a_plan_mission.py) · [02b_plan_mission_3d.py](examples/02b_plan_mission_3d.py) (watch it in 3D)

```python
mission = rk.Mission.load("PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml")
mission.achieve("(in red_cube box)")       # ask the robot to put the cube in the box
mission.holds("(inside red_cube box)")     # is the cube inside the box?
result = mission.run()                     # the result of the run
```
### 3. Test the robot’s behaviour

You can change the inputs of a scenario, such as the name of the host. The seed controls random events in the simulation.

```python
result = rk.run("Reception/scenarios/check_in.scenario.yaml", seed=3, inputs={"host": "Durand"})
```
To repeat a scenario, use an experiment file or specify the inputs and seeds in Python. This example runs all 60 combinations of two names, three arrival times and ten seeds. The report contains one result per run.

[Complete example](examples/03_play_scenarios.py)

```python
report = rk.Experiment("Reception/scenarios/check_in.scenario.yaml",
                       inputs={"host": ["Martin", "Durand"], "arrival": [-600, 0, 600]},
                       seeds=range(10)).run()
print(report.passed, len(report.failures))
report.save("check_in.report.json")
```
You can also use [pytest](examples/04_test_scenarios.py) to test the scenario with ten different seeds.

```python
@pytest.mark.parametrize("seed", range(10))
def test_check_in(seed):
    assert rk.run("Reception/scenarios/check_in.scenario.yaml", seed=seed).passed
```
### 4. Train a robot (reinforcement learning)

A policy is a rule that helps the robot choose an action from what it observes. To train a policy, you can run many copies of a scenario in parallel. RobotIK uses C++ threads to advance all copies by one step at a time.

[Tutorial](doc/tutorials/05-reinforcement-learning.md) · [05a_rl_random_search.py](examples/05a_rl_random_search.py) · [05b_rl_random_search_3d.py](examples/05b_rl_random_search_3d.py) (the result in 3D)

```python
env = rk.rl.VectorEnv("HelloWorld/scenarios/hello.scenario.yaml", count=128)
observations = env.reset()                                         # numpy arrays, (128, observation_size)
observations, rewards, terminated, truncated, infos = env.step(actions)
```
### 5. Use your own simulator

You can run a RobotIK scenario with Gazebo or a game engine. RobotIK controls the people in the scenario. It also checks if the expected conditions (assertions) are true. Your simulator controls the physics and the simulation time.

To connect your simulator, create a class based on `rk.Backend`. The example below shows where to call your simulator’s methods. See [06_desk_bridge.py](examples/06_desk_bridge.py) for a complete example.

```python
class MySimulator(rk.Backend):
    def reset(self, run):            # restore the initial state
        return rk.Snapshot(poses={"robot": rk.Pose((0.0, 0.0, 0.0))})

    def advance(self):               # one step of your simulator
        return rk.Snapshot(time=self.step(), poses={"robot": self.robot_pose()})

    def apply(self, answer):         # update the positions of the people
        for actor in answer.actors.values():
            self.move_person(actor.id, actor.position, actor.heading)

result = rk.run("my_package/scenarios/greeter.scenario.yaml", backend=MySimulator())
```
If your program controls the simulation loop, use `pyrobotik.external.Session` to communicate with RobotIK at each step.

[Guide to the simulation loop](doc/guides/own-the-loop.md) · [07_desk_session.py](examples/07_desk_session.py)

## 📚 Documentation

| Page | What you can do |
|------|-----------------|
| [Documentation index](doc/README.md) | Find a page by task |
| [Tutorials](doc/tutorials/README.md) | Learn step by step, from moving a robot to connecting your simulator |
| [Guides](doc/guides/README.md) | Use pytest, repeat a failed run or control the simulation loop |
| [Concepts](doc/concepts/README.md) | Understand how PyRobotIK works and what its limits are |
| [API](doc/reference/api.md), [Errors](doc/reference/errors.md), [Glossary](doc/reference/glossary.md) | Find a function, understand an error or learn a technical term |
| [examples/](examples/) | Run a script for each task in [What you can do](#-what-you-can-do) |
| [CHANGELOG.md](CHANGELOG.md) | See which changes may affect your code |

The [RobotIK documentation](https://github.com/Lecrapouille/Robotik/blob/master/doc/README.md) describes the file formats for worlds, scenarios, experiments and stories.

## 🧪 Run the tests

```bash
pip install -e ".[test]"
python3 bindings/build.py
python3 -m pytest
python3 tools/check_links.py
```
The tests use `ROBOTIK_BIN` to find the RobotIK programs. The default folder is `../Robotik/build/linux-gcc-debug/bin`. If pytest cannot find RobotIK, it skips the tests that need it. Tests for `Robot`, `Mission` and `rl` also need the native library.

The tests use three packages from the RobotIK build (`HelloWorld`, `Reception` and `PickAndPlace`). They also use `tests/Plugin/fixtures/scenarios_only` from the RobotIK repository. The tests run all the examples in the Python docstrings.

## 🚧 Planned features

The following features are planned for future versions.

- Access robot sensors and actuators from Python.
- Create a cell with several robots in Python.
- Write robot skills and scenarios in Python.
- Use an adapter for Stable-Baselines3.

See [What PyRobotIK does](doc/concepts/01-what-pyrobotik-does.md#-not-there-yet).

## 📜 License

You can use PyRobotIK under the GPL-3.0-or-later license or a commercial license. See [LICENSING.md](LICENSING.md).
