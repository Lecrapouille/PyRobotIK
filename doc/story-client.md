# Play a story in your simulator

[⏫ Documentation](README.md)

A RobotIK scenario can have a story: people walk, wait and speak, and react to what the robot does. `robotik-story` plays this story without the physics of RobotIK, so that another simulator can show the people. `pyrobotik.story` runs `robotik-story` and speaks its protocol from Python.

Your program is the bridge. Your simulator owns the time, the robot and the objects. The story owns the people.

## Before you start

- Build RobotIK (`make` in its folder). The program is `build/linux-gcc-debug/bin/robotik-story`.
- Install the package: `pip install -e .` in this folder. It needs Python 3.10 or later and no other package.
- Choose a scenario of a RobotIK package, for example `Reception/scenarios/welcome.scenario.yaml` in `build/linux-gcc-debug/lib/robotik/plugins/`.

## The loop of a bridge

```python
from pyrobotik.story import Pose, Sentence, StoryPlayer

with StoryPlayer(scenario, executable) as story:
    answer = story.reset(poses={"robot": robot_pose()})
    while not answer.finished:
        answer = story.step(sim_time(),
                            poses={"robot": robot_pose()},
                            values={"(skill_succeeded CheckIn)": checked_in()},
                            said=robot_sentences())
        for actor in answer.actors.values():
            move_person(actor.id, actor.position, actor.heading, actor.shown, actor.clip)
    answer = story.conclude()
```

1. `reset` builds the story and puts the people where the world file of the scenario puts them. Send it first, and to start again.
2. At each step of your simulator, `step` sends the time, the poses of your entities, your values and what your robot said. The answer tells where the people are and what they say.
3. `conclude` gives the final verdict of the assertions when you stop before the scenario ends.

[examples/reception_bridge.py](../examples/reception_bridge.py) is a complete bridge to a pretend simulator:

```bash
B=../Robotik/build/linux-gcc-debug
python3 examples/reception_bridge.py $B/bin/robotik-story $B/lib/robotik/plugins/Reception/scenarios/welcome.scenario.yaml
```

## What you send

| Argument | Meaning |
|----------|---------|
| `time` | Time of your simulator (s). It never goes back. 20 steps per second are enough for people who walk |
| `poses` | Where your entities are: `{"robot": Pose.from_yaw(x, y, z, yaw)}`. A person is refused: the story moves the people |
| `values` | Numbers the conditions of the story read. A plain name is a value (`"visitor_registered"`): the names sent with `reset` are the only ones the conditions may use. A name in parentheses answers a query that only your simulator knows, for example whether a skill succeeded: `"(skill_succeeded CheckIn)"`. Until you send it, it is 0 |
| `said` | What your robot said since the last step: `Sentence(speaker, id, text, to)`. The story hears it as `(said robot id)` |
| `seed` | (`reset` only) Seed of the drawn times and branches of the story |

## What you get

An `Answer` has:

| Field | Meaning |
|-------|---------|
| `actors` | Each person by id: `position`, `heading` (rad), `shown`, `clip` and `speed` (the animation to play), `speech`, `expression` and `weight` |
| `said` | What the people said since the last answer |
| `log` | The lines of the story since the last answer (events started, done, failed) |
| `checks` | The assertions of the scenario and their verdicts |
| `skipped` | The assertions `robotik-story` cannot judge, with the reason: they read what only a RobotIK mission measures |
| `outcome`, `passed`, `finished` | `running` until the scenario ends (timeout, `stop_when`, a failed assertion, `conclude`) |

A message that `robotik-story` refuses, or a program that stopped, raises `StoryError`. Without the `executable` argument, the client takes the environment variable `ROBOTIK_STORY`, then `robotik-story` on the `PATH`.

## Limits

- A story cannot use an action of a plugin (`jam` of DualArm, for example): no plugin is loaded.
- The name of a query in parentheses is not checked: a typo stays at 0.
