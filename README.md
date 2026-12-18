# PyRobotIK

Python for [RobotIK](https://github.com/Lecrapouille/Robotik): play robot scenarios, test them, connect your own simulator.

RobotIK simulates robots and judges their missions. A scenario file says what exists, what happens, and which assertions must hold; RobotIK plays it and gives a verdict. PyRobotIK plays these files from Python and gives the verdicts back as Python objects, in a few lines:

```python
import pyrobotik as rk

result = rk.run("HelloWorld/scenarios/reach.scenario.yaml")
print(result.passed, result.outcome)      # True controller succeeded
for check in result.checks:
    print(check)                          # [PASS] (< reach.error 0.02)  (reach.error = 0.019558)
```

## 🚀 Install

PyRobotIK is pure Python (3.10 or later) and needs no other package. It drives the programs of a built RobotIK.

1. Build RobotIK: follow [its README](https://github.com/Lecrapouille/Robotik) (`make` in its folder).
2. Install PyRobotIK:

```bash
git clone https://github.com/Lecrapouille/PyRobotik.git
cd PyRobotik
pip install -e .
```

3. Tell PyRobotIK where the programs of RobotIK are (or put that folder on your `PATH`):

```bash
export ROBOTIK_BIN=~/Robotik/build/linux-gcc-debug/bin
```

Then follow [Play your first scenario](doc/tutorials/01-play-a-scenario.md).

## 🧭 What you can do

Play a scenario, with another seed or other values of its inputs:

```python
result = rk.run("Reception/scenarios/check_in.scenario.yaml", seed=3, inputs={"host": "Durand"})
```

Play many runs: an experiment file, or every combination of inputs and seeds. A report is a list of results:

```python
report = rk.Experiment("Reception/scenarios/check_in.scenario.yaml",
                       inputs={"host": ["Martin", "Durand"], "arrival": [-600, 0, 600]},
                       seeds=range(10)).run()
print(report.passed, len(report.failures))
report.save("check_in.report.json")
```

Test your scenarios with pytest:

```python
@pytest.mark.parametrize("seed", range(10))
def test_check_in(seed):
    assert rk.run("Reception/scenarios/check_in.scenario.yaml", seed=seed).passed
```

Play a scenario with your own simulator (Gazebo, a game engine): RobotIK moves the people of the story and judges the assertions, your simulator owns the physics and the time. Write a `Backend` once:

```python
class MySimulator(rk.Backend):
    def reset(self, run):            # put the world back at its start
        return rk.Snapshot(poses={"robot": rk.Pose((0.0, 0.0, 0.0))})

    def advance(self):               # one step of your simulator
        return rk.Snapshot(time=self.step(), poses={"robot": self.robot_pose()})

    def apply(self, answer):         # move the people where RobotIK puts them
        for actor in answer.actors.values():
            self.move_person(actor.id, actor.position, actor.heading)

result = rk.run("my_package/scenarios/greeter.scenario.yaml", backend=MySimulator())
```

`pyrobotik.external.Session` is the step-by-step protocol under it, for a program that must own its loop ([Own the loop of your simulator](doc/guides/own-the-loop.md)).

## 📚 Documentation

| Page | For |
|------|-----|
| [Documentation map](doc/README.md) | every page, by what you need now |
| [Tutorials](doc/tutorials/README.md) | learn by doing: a scenario, many runs, your simulator |
| [Guides](doc/guides/README.md) | pytest, play a failed run again, own the loop |
| [Concepts](doc/concepts/README.md) | what PyRobotIK does, another simulator, what is not there yet |
| [API](doc/reference/api.md), [Errors](doc/reference/errors.md), [Glossary](doc/reference/glossary.md) | look up a name, a message, a word |
| [examples/](examples/) | `desk_bridge.py` (a backend), `desk_session.py` (a session) |
| [CHANGELOG.md](CHANGELOG.md) | what changed, and what breaks |

The files that PyRobotIK plays (world, scenario, experiment, story) are described in the [RobotIK documentation](https://github.com/Lecrapouille/Robotik/blob/master/doc/README.md).

## 🧪 Test

```bash
pip install -e ".[test]"
python3 -m pytest
python3 tools/check_links.py
```

The tests that need RobotIK find it with `ROBOTIK_BIN` (else `../Robotik/build/linux-gcc-debug/bin`) and are skipped without it. They play the HelloWorld and Reception packages of the RobotIK build, the `tests/Plugin/fixtures/scenarios_only` package of the RobotIK repository, and every example of the docstrings.

## 🚧 Not there yet

PyRobotIK plays scenarios; it does not yet drive one robot from Python. A native binding is planned: joints, forward and inverse kinematics and sensors of a robot, cells of several robots, missions and skills in Python, reinforcement learning environments (Gymnasium). See [What PyRobotIK does](doc/concepts/01-what-pyrobotik-does.md#-not-there-yet).

## 📜 License

GPL-3.0-or-later, or a commercial license: [LICENSING.md](LICENSING.md).
