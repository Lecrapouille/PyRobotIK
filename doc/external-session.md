# Play a scenario with your simulator

[⏫ Documentation](README.md)

A RobotIK scenario whose physics is `backend: external` is played with another simulator. Your simulator owns the physics and the time: it moves the robot and the objects. RobotIK plays the scenario on what your simulator sends: the story moves the people, the assertions are judged. `pyrobotik.external` speaks to a RobotIK host from Python.

Your program is the bridge. It sends what your simulator measures and moves the people of your simulator where the answers put them.

## Before you start

- Build RobotIK (`make` in its folder). The hosts are `build/linux-gcc-debug/bin/robotik-run` (no window) and `robotik-sim` (to watch the run).
- Install the package: `pip install -e .` in this folder. It needs Python 3.10 or later and no other package.
- Write the scenario in a RobotIK package (a folder with a `plugin.yaml`; a package of scenarios needs no library), with `physics: { backend: external }`. The robot, the props and the actors are those of its world file: give them the ids of the models of your simulator. A robot that speaks has a `speaker` actuator.

## The loop of a bridge

```python
from pyrobotik.external import Pose, Sentence, Session

with Session.launch(scenario, "robotik-run") as session:
    answer = session.reset(poses=poses_of_all_my_models())
    while not answer.finished:
        answer = session.step(sim_time(),
                              poses={"robot": robot_pose()},
                              values={"(skill_succeeded CheckIn)": checked_in()},
                              said=robot_sentences())
        for actor in answer.actors.values():
            move_person(actor.id, actor.position, actor.heading, actor.shown)
```

1. `Session.launch` starts the host on a free port and connects; `options` go on its command line, as `options=["--exit-with-client"]` for robotik-sim to exit with the session. `Session(host, port)` connects to a host started apart, for example `robotik-sim scenario.yaml --external 7600` to watch the run.
2. `reset` starts the episode: the robot, the props and the actors start where your poses put them; the clock starts at 0. Send it first, and to start again.
3. At each step of your simulator, `step` sends the time, the poses, the values and what your robot said. The answer tells where the people are and what they say.
4. `conclude` gives the final verdict of the assertions when you stop before the scenario ends. Leaving the `with` block ends the session and waits for a launched host: robotik-run prints its report and exits; robotik-sim shows the verdict and stays open to look at the run, and the block ends when you close its window. A launched host that crashes raises `ExternalError` with the signal that killed it (`robotik-sim crashed (SIGSEGV; ...)`), at the next message or at the end of the block.

[examples/desk_bridge.py](../examples/desk_bridge.py) is a complete bridge to a pretend simulator:

```bash
B=../Robotik/build/linux-gcc-debug
python3 examples/desk_bridge.py $B/bin/robotik-run ../Robotik/tests/Plugin/fixtures/scenarios_only/scenarios/desk_external.scenario.yaml
```

## The runs of an experiment

`Session.launch` of an experiment (with robotik-run) plays its runs one after the other on one session. `next()` records the run in progress and tells the next one; it returns None when every run was played:

```python
with Session.launch("my_package/experiments/greeter.experiment.yaml") as session:
    while (run := session.next()) is not None:
        prepare_world(run.inputs)          # e.g. {"approach": "back", "host_ready": "false"}
        answer = session.reset(poses=poses_of_all_my_models())
        while not answer.finished:
            answer = session.step(...)
```

A `Run` has `index` and `count`, `case` (its id in the experiment), `scenario`, `seed` (a `reset` without seed keeps it) and `inputs`: the value of each input of the scenario, as text, defaults included. Prepare your world for them before the `reset`. A run you never ask for is reported as not played, unless you asked for a run by its index: you chose your runs then, and the report holds only those you played.

`runs()` lists the runs before you play any, to show them or to choose some. No run is opened yet: a `Run` of the list has `seed` None when it takes the seed of its scenario, and `inputs` holds only the values it gives. `next(index)` opens the run of `index`, again if it was played (to play a failed run again); the next `next()` opens the run that follows it:

```python
with Session.launch("my_package/experiments/greeter.experiment.yaml") as session:
    failed = [run.index for run in session.runs() if run.inputs.get("approach") == "back"]
    for index in failed:
        run = session.next(index)
        ...
```

## What you send

| Argument | Meaning |
|----------|---------|
| `time` | (`step` only) Time since the `reset` (s). It always moves forward. 20 steps per second are enough for people who walk |
| `poses` | Where your entities are: `{"robot": Pose.from_yaw(x, y, z, yaw)}`. A robot: its base. A prop or an actor: where it starts, in a `reset` only. A name the world file does not have is ignored: send all your models |
| `joints` | The joints of a robot: `{"robot": {"joint1": 0.3}}` |
| `values` | The metrics of `physics.metrics` and the answers to the queries of `physics.queries`, by the term of the query: `{"(skill_succeeded CheckIn)": 1}`. Until you send it, a value is 0 |
| `said` | (`step` only) What your robot said since the last step: `Sentence(speaker, id, text, to)`. The story hears it as `(said robot id)` |
| `seed` | (`reset` only) Seed of the drawn times and branches of the story |

## What you get

An `Answer` has:

| Field | Meaning |
|-------|---------|
| `actors` | Each person by id: `position`, `heading` (rad), `shown`, `speed` (m/s), `speech` |
| `said` | What the people said since the last answer |
| `log` | The lines of the story since the last answer (events started, done, failed) |
| `checks` | The assertions of the scenario and their verdicts |
| `outcome`, `passed`, `finished` | `running` until the scenario ends (timeout, `stop_when`, a failed assertion, `conclude`) |

A message that RobotIK refuses raises `ExternalError` and changes nothing; so does a host that left. The calls block until RobotIK answers, about a millisecond.

## Limits

- Nothing is simulated in RobotIK: a range sensor sees nothing, a force sensor measures nothing.
- A prop moves only at a `reset`.
