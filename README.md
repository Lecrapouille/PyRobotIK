# PyRobotIK

Python for [RobotIK](https://github.com/Lecrapouille/Robotik). This repository holds the Python code; RobotIK keeps the C++.

## pyrobotik.external

A client of the external backend of RobotIK: another simulator owns the physics and the time, RobotIK plays the scenario on what it sends (the people: where they walk, what they say; the assertions). Pure Python, no dependency. It talks over TCP to `robotik-run --external` (no window) or `robotik-sim --external` (to watch the run). The protocol (JSON-RPC 2.0, one JSON object per line) is described in RobotIK: `doc/reference/external-simulator.md`. It is the contract between the two repositories.

```bash
pip install -e .
```

```python
from pyrobotik.external import Pose, Sentence, Session

with Session.launch("my_package/scenarios/greeter.scenario.yaml", "robotik-run") as session:
    answer = session.reset(poses={"robot": Pose.from_yaw(0.0, 0.0, 0.0, 0.0)})
    answer = session.step(0.05, poses={"robot": robot_pose()},
                          values={"(skill_succeeded CheckIn)": 1},
                          said=[Sentence("robot", "hello", "Hello!")])
    for actor in answer.actors.values():
        move_person(actor.id, actor.position, actor.heading, actor.shown)
```

`Session(host, port)` connects to a host started apart, for example `robotik-sim scenario.yaml --external 7600`. `Session.launch` of an experiment plays its runs one after the other: `session.next()` tells each run (its case, seed and inputs), then None; `session.runs()` lists them first, and `session.next(index)` plays the run of an index, again if it was played.

## Documentation

[doc/](doc/README.md): how to play a scenario with your simulator. [examples/](examples/): a bridge to a pretend simulator.

## Test

Build RobotIK (`make` in its folder), then:

```bash
B=../Robotik/build/linux-gcc-debug
F=../Robotik/tests/Plugin/fixtures/scenarios_only
python3 tests/test_external_session.py $B/bin/robotik-run $F/scenarios/desk_external.scenario.yaml $F/experiments/desk_external.experiment.yaml
```

## Later

A wrapper of RobotIK itself (bindings, the pool of RL environments).
