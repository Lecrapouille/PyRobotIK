# PyRobotIK

Python for [RobotIK](https://github.com/Lecrapouille/Robotik). This repository holds the Python code; RobotIK keeps the C++.

## pyrobotik.story

A client of `robotik-story`, the RobotIK program that plays the story of a scenario (the people: where they walk, what they say) for another simulator. Pure Python, no dependency. The protocol (one JSON object per line) is described in RobotIK: `doc/reference/story-player.md`. It is the contract between the two repositories.

```bash
pip install -e .
```

```python
from pyrobotik.story import Pose, Sentence, StoryPlayer

with StoryPlayer("my_package/scenarios/greeter.scenario.yaml", "robotik-story") as story:
    answer = story.reset(poses={"robot": Pose.from_yaw(0.0, 0.0, 0.0, 0.0)})
    answer = story.step(0.05, poses={"robot": robot_pose()},
                        values={"(skill_succeeded CheckIn)": 1},
                        said=[Sentence("robot", "hello", "Hello!")])
    for actor in answer.actors.values():
        move_person(actor.id, actor.position, actor.heading, actor.shown)
```

Without its path, the client takes `ROBOTIK_STORY`, then `robotik-story` on the `PATH`. A query of a mission that the story reads (`(skill_succeeded CheckIn)`) is answered by the bridge in `values`, with the term as name.

## Documentation

[doc/](doc/README.md): how to play a story in your simulator. [examples/](examples/): a bridge to a pretend simulator.

## Test

Build RobotIK (`make` in its folder), then:

```bash
B=../Robotik/build/linux-gcc-debug
python3 tests/test_story_client.py $B/bin/robotik-story $B/lib/robotik/plugins/Reception/scenarios/welcome.scenario.yaml
```

## Later

A wrapper of RobotIK itself (bindings, the pool of RL environments).
