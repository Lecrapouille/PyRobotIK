# 🎓 Play your first scenario

[⏫ Tutorials](README.md)

You want to know whether a robot does its job. In RobotIK, the job and the test of the job are written in a **scenario** file: what exists (a robot, a table, a cube), what happens, and the **assertions**, the conditions that must hold for the run to pass. In this tutorial, you play a scenario from Python and you read its verdict. You need no robotics knowledge.

## 🧰 Before you start

PyRobotIK drives the programs of RobotIK. Build RobotIK first: follow its [README](https://github.com/Lecrapouille/Robotik) (run `make` in its folder). The programs are then in `build/linux-gcc-debug/bin` of the RobotIK folder.

Install PyRobotIK. It needs Python 3.10 or later and no other package:

```bash
git clone https://github.com/Lecrapouille/PyRobotik.git
cd PyRobotik
pip install -e .
```

Tell PyRobotIK where the programs of RobotIK are. Replace `~/Robotik` with the folder of RobotIK on your computer:

```bash
export ROBOTIK_BIN=~/Robotik/build/linux-gcc-debug/bin
```

If you prefer, put that folder on your `PATH` instead. Without either, PyRobotIK stops with an error that says what to do ([Errors](../reference/errors.md)).

The scenarios of this tutorial come with RobotIK: the build copies its tutorial package, HelloWorld, next to the programs. Go to that folder, so that the paths of the scenarios stay short:

```bash
cd $ROBOTIK_BIN/../lib/robotik/plugins
ls HelloWorld/scenarios
```

```text
hello.scenario.yaml  reach.scenario.yaml  skills.bt.yaml  skills_retry.bt.yaml  skills.scenario.yaml  wave.scenario.yaml
```

## 📄 The scenario

Open `HelloWorld/scenarios/reach.scenario.yaml`. A 6-axis arm must move its tool three centimetres forward:

```yaml
scenario:
  id: reach
  description: Move the tool three centimetres forward with inverse kinematics.
  world: worlds/arm.world.yaml
  seed: 1
  timeout: 30
  assertions:
    - controller.success
    - { condition: (< reach.error 0.02), within: 5.0 }
```

The `world` file says what exists: here, the arm. The program that moves the arm (the controller) is C++ code of the HelloWorld package; you do not need to read it. The two assertions are the test: the controller must say that it succeeded, and within 5 seconds the distance between the tool and its target (`reach.error`, in metres) must be less than 2 cm. The [scenario file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/scenario-file.md) page of RobotIK describes every key.

## ▶ Play it

Start Python in the plugins folder and play the scenario:

```python
>>> import pyrobotik as rk
>>> result = rk.run("HelloWorld/scenarios/reach.scenario.yaml")
>>> result
Result('reach', case='default', seed=1, passed=True, outcome='controller succeeded')
```

`rk.run` started `robotik-run`, the RobotIK program that plays a scenario without a window. RobotIK simulated the arm, judged the assertions, and wrote a report. PyRobotIK read the report and gave you a `Result`. The run took less than a tenth of a second: a simulation runs as fast as the computer can, not at the speed of the clock on the wall.

## 🔍 Read the result

`passed` is the answer most programs need:

```python
>>> result.passed
True
```

`checks` gives the verdict of each assertion, in the order of the scenario file. The text in brackets is the value that decided:

```python
>>> for check in result.checks:
...     print(check)
...
[PASS] controller.success  (controller.success = 1)
[PASS] (< reach.error 0.02)  (reach.error = 0.019558)
```

The tool stopped 1.96 cm from its target: inside the 2 cm the assertion allows, but close to the limit. That is the kind of fact a verdict alone hides, and the reason to read the checks.

The result also tells why the run ended, when, and the values that RobotIK measured at the end (the **metrics**):

```python
>>> result.outcome, result.time
('controller succeeded', 0.27)
>>> result.metrics
{'time': 0.27}
>>> print(result)
[PASS] default seed=1 controller succeeded at 0.27 s
```

The times are in seconds of simulated time. [API](../reference/api.md#-result) lists every field of a `Result`.

## 🎲 The seed

A scenario can draw random values: the noise of a camera, where a cube starts. The **seed** fixes these draws. The scenario file gives one (`seed: 1`); give another one to play another variant of the run:

```python
>>> rk.run("HelloWorld/scenarios/reach.scenario.yaml", seed=3).seed
3
```

The same scenario with the same seed plays the same run again, on any computer. When a run fails, its seed is how you play it again ([Play a failed run again](../guides/replay-a-failed-run.md)).

## 🧪 Try

Play the other lessons of HelloWorld: `wave.scenario.yaml` (the arm swings its base joint) and `skills.scenario.yaml` (a behavior tree runs the skills Home, Wave, then Home again). Print the checks of each one. Then give `verbose=True` to `rk.run`: PyRobotIK prints what RobotIK prints, with its trace (what each skill does, and when).

## 🔗 Next

You played one run. Next: [Many runs in one call](02-many-runs.md), to play the variants of a scenario and compare them.
