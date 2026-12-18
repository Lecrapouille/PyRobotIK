# 🧭 Own the loop of your simulator

[⏫ Guides](README.md)

Goal: your program sends each step to RobotIK itself, with `pyrobotik.external.Session`. A `Backend` ([Connect your simulator](../tutorials/06-your-simulator.md)) is simpler: `Simulation` runs the loop and calls your methods. Use a session when the loop is not yours to give: your simulator calls your code at each step (a plugin of a game engine, a ROS node), your program is an asyncio program, or you want to watch the run in `robotik-sim`.

## 🪜 Steps

1. Write the scenario with `physics: { backend: external }` in a RobotIK package (a folder with a `plugin.yaml` that lists it; a package of scenarios needs no library). Give the robot, the props and the actors of its world file the ids of the models of your simulator. A robot that speaks has a `speaker` actuator.

2. Open a session, reset, then step until the run ends:

```python
from pyrobotik.external import Pose, Sentence, Session

with Session.launch(scenario) as session:
    answer = session.reset(poses=poses_of_all_my_models())
    while not answer.finished:
        answer = session.step(sim_time(),
                              poses={"robot": robot_pose()},
                              values={"(skill_succeeded CheckIn)": checked_in()},
                              said=robot_sentences())
        for actor in answer.actors.values():
            move_person(actor.id, actor.position, actor.heading, actor.shown)
    print(answer.passed, [str(check) for check in answer.checks])
```

`Session.launch` starts `robotik-run` (found as `rk.run` finds it: `ROBOTIK_BIN`, then the `PATH`) on a free port and connects. `reset` starts the run: the robot, the props and the actors start where your poses put them, and the clock starts at 0. At each step of your simulator, `step` sends the time, the poses, the values and what your robot said; the answer tells where the people are and what they say.

3. End the session: leave the `with` block, or call `close()`. If your simulator stops before the scenario ends, call `conclude()` first: every pending assertion gets its final verdict.

[examples/07_desk_session.py](../../examples/07_desk_session.py) is a complete program:

```bash
python3 examples/07_desk_session.py $ROBOTIK_BIN/robotik-run $DESK/scenarios/desk_external.scenario.yaml
```

## 👀 Watch the run

Give `robotik-sim` instead of `robotik-run`: `Session.launch(scenario, "robotik-sim")` opens its window, and the run is shown as your program plays it. When the session ends, `robotik-sim` shows the verdict and stays open; the `with` block ends when you close its window. Add `options=["--exit-with-client"]` for it to exit with the session.

To connect to a host started apart, start it with a port, then connect with `Session(host, port)`:

```bash
robotik-sim my_package/scenarios/greeter.scenario.yaml --external 7600
```

```python
with Session("127.0.0.1", 7600) as session:
    ...
```

## 🔁 The runs of an experiment

`Session.launch` of an experiment plays its runs one after the other on one session. `next()` records the run in progress and tells the next one; it returns None when every run was played:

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
    chosen = [run.index for run in session.runs() if run.inputs.get("approach") == "back"]
    for index in chosen:
        run = session.next(index)
        ...
```

## 💡 Tips

- The calls block until RobotIK answers, about a millisecond: an asyncio program may call them from its event loop. A session is not thread-safe: send the messages from one thread.
- `Session.launch(..., quiet=True)` hides what the host prints. Its error messages are kept and quoted in the `ExternalError` when it fails.
- `options` go on the command line of the host: `["--seed", "3"]`, `["--input", "host=Durand"]`, `["--report", "r.json"]` to keep the report of the runs (`rk.Report.load` reads it).
- A message that RobotIK refuses raises `ExternalError` and changes nothing: the session stays usable. A host that crashed raises `ExternalError` with the signal that killed it (`robotik-run crashed (SIGSEGV)`), at the next message or at the end of the block.

## 🔗 See also

- [API](../reference/api.md#-pyrobotikexternal): every argument of `Session`, and the fields of `Answer`, `Actor`, `Run`.
- [Another simulator](../concepts/02-another-simulator.md): who does what, who owns the time.
- The protocol: [Another simulator](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/external-simulator.md) in RobotIK, for a client in another language.
