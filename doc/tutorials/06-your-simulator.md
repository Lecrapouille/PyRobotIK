# 🎓 Connect your simulator

[⏫ Tutorials](README.md)

You already have a simulator: Gazebo, Isaac, a game engine, your own Python program. It moves your robot well, but it has no people who walk and talk, and nothing judges whether the robot did its job. RobotIK can do these two parts while your simulator keeps the physics and the time. In this tutorial, you connect a small pretend simulator to RobotIK with a `Backend`, and you see a run pass, then fail. [Another simulator](../concepts/02-another-simulator.md) explains who does what.

You need the setup of [the first tutorial](01-drive-a-robot.md#-install) and the RobotIK repository: the scenario of this page is a test file of RobotIK, in `tests/Plugin/fixtures/scenarios_only`. Work in the `examples` folder of PyRobotIK, and keep the path of that package in a variable:

```bash
cd PyRobotik/examples
export DESK=~/Robotik/tests/Plugin/fixtures/scenarios_only
```

## 📄 The scenario

`$DESK/scenarios/desk_external.scenario.yaml` has a robot at a desk and a visitor. When the robot says hello, she answers "Hi robot". When the robot tells that it checked her in, she walks to the desk:

```yaml
scenario:
  id: desk_external
  world: worlds/desk.world.yaml
  timeout: 20
  stop_when: (event_done go)
  physics:
    backend: external
    queries: [ skill_succeeded ]
  story:
    places: { at_desk: { of: desk, at: [-0.6, 0.0] } }
    events:
      - { id: answer, actor: visitor, start: (said robot hello),
          actions: [ { say: { id: hi, text: "Hi robot", to: robot } } ] }
      - { id: go, actor: visitor, start: (skill_succeeded CheckIn),
          actions: [ { walk_to: at_desk } ] }
  assertions:
    - { name: she answers, condition: (said visitor hi), eventually: true }
    - { name: she reaches the desk, condition: (at visitor at_desk 0.15), eventually: true }
```

Three lines make it a scenario for another simulator. `backend: external` says that RobotIK simulates nothing: your simulator sends the time and where the robot is. `queries: [ skill_succeeded ]` says that your simulator answers the question `(skill_succeeded CheckIn)`, because the robot program runs in your simulator, not in RobotIK. The `story` is the part of RobotIK: it moves the visitor and makes her talk. The [story file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/story-file.md) page of RobotIK describes it.

## 🔌 The backend

A `Backend` is your simulator, seen by RobotIK. It has three methods. `reset` puts your world back at its start. `advance` moves your simulator by one step and returns what it measures, in a `Snapshot`. `apply` receives the answer of RobotIK: where the people are now, and what they said.

`examples/06_desk_bridge.py` has the backend of a pretend simulator; this page shows it without its prints. Its robot does not move. It says hello at 0.5 s, and its check-in succeeds at 2 s:

```python
import pyrobotik as rk

STEP = 0.05  # s: 20 steps per second are enough for people who walk


class Desk(rk.Backend):
    def reset(self, run):
        self.time = 0.0
        return rk.Snapshot(poses={"robot": rk.Pose((0.0, 0.0, 0.0))})

    def advance(self):
        self.time = round(self.time + STEP, 2)
        said = [rk.Sentence("robot", "hello", "Hello!", "visitor")] if self.time == 0.5 else []
        checked_in = 1.0 if self.time >= 2.0 else 0.0
        return rk.Snapshot(
            time=self.time,
            poses={"robot": rk.Pose((0.0, 0.0, 0.0))},
            values={"(skill_succeeded CheckIn)": checked_in},
            said=said,
        )

    def apply(self, answer):
        for actor in answer.actors.values():
            ...  # move the person actor.id to actor.position, facing actor.heading
```

In a real simulator, `advance` calls the step function of the simulator and reads the pose of the robot from it, and `apply` moves the 3D model of each person. The time of each snapshot must grow: it is the clock of your simulator. A `Pose` is a position in metres and an orientation; `rk.Pose.from_yaw(x, y, z, yaw)` gives one turned about the vertical axis.

## ▶ Play it

Give the backend to `rk.run`, as in [the second tutorial](02-play-a-scenario.md):

```python
>>> import os
>>> import pyrobotik as rk
>>> import importlib
>>> Desk = importlib.import_module("06_desk_bridge").Desk          # examples/06_desk_bridge.py
>>> scenario = os.path.expandvars("$DESK/scenarios/desk_external.scenario.yaml")
>>> result = rk.run(scenario, backend=Desk())
>>> result
Result('desk_external', case='default', seed=0, passed=True, outcome='stop condition')
>>> for check in result.checks:
...     print(check)
...
[PASS] she answers  ((said visitor hi) = 1)
[PASS] she reaches the desk  ((at visitor at_desk 0.15) = 1)
```

`rk.run` started `robotik-run --external`, called `reset`, then `advance` and `apply` at each step until the scenario ended. Here the run stopped when the visitor reached the desk (`stop_when: (event_done go)`). To see where she walks, run the example as a script: `python3 06_desk_bridge.py $DESK/scenarios/desk_external.scenario.yaml` prints her position every half second.

## 💥 A run that fails

Change the robot: it never says hello. Derive from `Desk` and remove what the robot says:

```python
>>> class Silent(Desk):
...     def advance(self):
...         now = super().advance()
...         return rk.Snapshot(time=now.time, poses=now.poses, values=now.values)
...
>>> result = rk.run(scenario, backend=Silent())
>>> print(result)
[FAIL] default seed=0 stop condition at 2.8 s
    [FAIL] she answers  ((said visitor hi) = 0, never true)
>>> result.story
['2.00 s go: started', '2.80 s go: done']
```

The visitor still walked to the desk once the check-in succeeded, but she never answered, because nobody greeted her. A failed assertion is not a Python error: the run was played, and its result says what went wrong. `result.story` tells what the people did and when.

A Python error is for a run that cannot go on. If the clock of your simulator does not move, RobotIK refuses the step:

```text
pyrobotik.external.ExternalError: RobotIK refused step (-32602): the time must move forward: 0 s after 0 s
```

## 🔁 The runs of an experiment

`$DESK/experiments/desk_external.experiment.yaml` plays the same scenario with the seeds 1 and 2. Give it to `Experiment` with the backend:

```python
>>> report = rk.Experiment(os.path.expandvars("$DESK/experiments/desk_external.experiment.yaml"), backend=Desk()).run()
>>> report.passed, [result.seed for result in report]
(True, [1, 2])
```

Before each run, `reset` receives a `Run`: its seed and the values of its inputs. Read them there to build the variant of the run in your simulator.

## 🔗 Next

You finished the tutorials. To make these runs part of your tests, read [Test scenarios with pytest](../guides/test-with-pytest.md). If your simulator calls your code (and not the other way round), read [Own the loop of your simulator](../guides/own-the-loop.md).
