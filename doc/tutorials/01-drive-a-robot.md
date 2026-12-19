# 🎓 Drive a robot

[⏫ Tutorials](README.md)

You want to move a robot arm from Python: set where each joint goes, watch it get there, and ask which joint values put the tool at a point. In this tutorial, you install PyRobotIK, open a 6-axis arm simulated by MuJoCo, move its joints, and use forward and inverse kinematics. You need no robotics knowledge: each word is explained when it first appears.

## 🧰 Install

PyRobotIK gives RobotIK to Python, so RobotIK comes first. Build it: follow its [README](https://github.com/Lecrapouille/Robotik) (run `make` in its folder). Its programs and libraries are then in `build/linux-gcc-debug` of the RobotIK folder.

Install PyRobotIK. It needs Python 3.10 or later; the reinforcement learning of [the fifth tutorial](05-reinforcement-learning.md) also needs numpy.

```bash
git clone https://github.com/Lecrapouille/PyRobotik.git
cd PyRobotik
pip install -e .
```

Build the C interface of RobotIK: a small library of RobotIK that runs it inside your Python program. The script finds RobotIK next to PyRobotIK (`../Robotik`), runs `make robotik-c` there, and records the build; give `--robotik <folder>` if RobotIK is elsewhere.

```bash
python3 bindings/build.py
```

```text
make robotik-c in /home/me/Robotik
PyRobotIK uses /home/me/Robotik/build/linux-gcc-debug/lib/librobotik-c.so
```

Last, tell PyRobotIK where the programs of RobotIK are, for the tutorials that play scenarios. Replace `~/Robotik` with the folder of RobotIK on your computer:

```bash
export ROBOTIK_BIN=~/Robotik/build/linux-gcc-debug/bin
```

Then start Python in the folder of the packages of RobotIK, where the next tutorials find their scenarios:

```bash
cd $ROBOTIK_BIN/../lib/robotik/plugins
python3
```

## 🤖 Open a robot

```python
>>> import pyrobotik as rk
>>> robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")
>>> robot
Robot('robotik.robots.generic.arm6.robot_6axis', joints=6, time=0)
```

`robotik.robots.generic.arm6.robot_6axis` names a model of RobotIK: the file `robot_6axis.urdf` of the pack `robotik.robots.generic.arm6`. A **URDF** file describes the parts of a robot and how they are linked; you can also give the path of your own URDF file. RobotIK built the robot and its physics: MuJoCo, a physics engine, moves it with gravity, motors and inertia.

## 🦾 Move the joints

A **joint** is where two parts of the robot turn (or slide) against each other, as your elbow. This arm has six:

```python
>>> robot.joints.names
['joint1', 'joint2', 'joint3', 'joint4', 'joint5', 'joint6']
>>> robot.joints["joint2"].limits
JointLimits(lower=-1.57079, upper=1.57079, velocity=1.8, effort=inf)
```

An angle is in radians: 1.57 rad is a quarter turn (90°). Each joint has a **target**, where its motor takes it. Give one target per joint, then let the simulation run for 2 seconds:

```python
>>> robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
>>> robot.run(2)
>>> [round(q, 3) for q in robot.joints.positions]
[0.0, 0.505, 0.002, 1.0, 0.0, 0.0]
```

Nothing moves until `run`: the simulation has its own clock, which moves only when you ask (`robot.time` reads it). `run(2)` advanced it by 2 seconds in steps of 10 ms, as fast as the computer can.

`joint2` stopped at 0.505 rad, not 0.5: the motor holds the arm against gravity with a small error, as a real motor does. `reached` tells whether a joint is at its target within a tolerance and has stopped:

```python
>>> robot.joints["joint2"]
Joint('joint2', position=0.505, target=0.5)
>>> robot.joints.reached(tolerance=0.01)
True
```

To move some joints only, give a dict: `robot.joints.targets = {"joint2": 0.3}`. The others keep their target. A joint also has `velocity` (rad/s) and `effort` (the torque of its motor, N.m).

## 📍 Where is the tool

The end of the arm carries a frame called `tool0`, where a tool would be mounted. **Forward kinematics** computes where a frame is from the joint values. `fk` gives its pose (a position in metres and an orientation) in the frame of the base of the robot:

```python
>>> pose = robot.fk("tool0")
>>> [round(v, 3) for v in pose.position]
[0.414, 0.0, 1.147]
```

The tool is 41 cm in front of the base and 1.15 m high. `fk` can also compute at other joint values, without moving the robot: `robot.fk("tool0", joints=[0, 0, 0, 0, 0, 0])`.

## 🎯 Reach a point

**Inverse kinematics** answers the reverse question: which joint values put the tool at a given point? `ik` computes them; the robot does not move:

```python
>>> q = robot.ik("tool0", position=(0.4, 0, 0.5))
>>> [round(v, 3) for v in q]
[-0.111, -0.076, 2.106, 0.902, 0.471, 0.0]
>>> [round(v, 3) for v in robot.fk("tool0", joints=q).position]
[0.4, 0.0, 0.5]
```

Forward kinematics at `q` confirms the answer. Now give `q` as the targets and let the arm move:

```python
>>> robot.joints.targets = q
>>> robot.run(2)
>>> [round(v, 3) for v in robot.fk("tool0").position]
[0.41, -0.001, 0.515]
```

The tool is within 2 cm of the point: the error of the motors again. A point out of reach has no answer, and `ik` returns None:

```python
>>> print(robot.ik("tool0", position=(2.0, 0, 0)))
None
```

`ik` also takes an `orientation`, a quaternion (w, x, y, z), to choose how the tool points; and a `seed`, joint values to start the search from, to choose between two solutions (elbow up or down).

## 🧪 Try

Write a control loop: at each step of 10 ms, read `robot.joints["joint1"].position` and set a target that follows a sine (`math.sin(robot.time)`), then call `robot.step()`. Print the position every 0.5 s and compare it with the target. That is the job of a robot controller.

## 🔗 Next

You drove one robot. Next: [Play your first scenario](02-play-a-scenario.md), to test a robot program against assertions.
