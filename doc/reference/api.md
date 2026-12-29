# 📖 API

[⏫ Reference](README.md)

Every public name of PyRobotIK. Import them from `pyrobotik` (`import pyrobotik as rk`), the session from `pyrobotik.external`, and the environments of reinforcement learning from `rk.rl`. `Robot`, `Mission`, `rk.rl`, `Window`, `Offscreen` and `Plot` need the native part (`python3 bindings/build.py`); `Plot` needs matplotlib too; the other names do not. `help(rk.run)` in Python gives the same text as the docstrings. Times are in seconds, distances in metres, angles in radians.

```mermaid
classDiagram
    direction LR
    class Experiment {
        +run() Report
        +combinations()
    }
    class Simulation {
        +run() Report
    }
    class Backend {
        +reset(run) Snapshot
        +advance() Snapshot
        +apply(answer)
    }
    class Report {
        +name
        +results
        +passed
        +failures
        +skipped
        +save(path)
        +load(path)$
    }
    class Result {
        +scenario, case, seed, inputs
        +passed, outcome, time
        +checks, metrics, story, error
        +failures
    }
    class Check {
        +name, phase, verdict
        +detail, value, expected
        +passed, failed
    }
    class Session {
        +launch(scenario)$
        +reset() Answer
        +step(time) Answer
        +next() Run
        +conclude() Answer
    }
    Experiment ..> Report : run()
    Experiment ..> Simulation : with a backend
    Simulation ..> Report : run()
    Simulation --> Backend : calls
    Simulation --> Session : uses
    Report o-- Result
    Result o-- Check
```

The native part, with its 3D view:

```mermaid
classDiagram
    direction LR
    class Robot {
        +step(dt, count)
        +run(duration)
        +picture(width, height)
    }
    class Mission {
        +load(path, seed, view)$
        +run() Result
        +achieve(goals) bool
        +picture(width, height)
    }
    class VectorEnv {
        +reset()
        +step(actions)
        +picture(width, height)
    }
    class Window {
        +is_open
        +draw(now)
        +set_trail(frame, points)
        +mark(pose)
    }
    class Offscreen
    class Plot
    Robot --> Window : view=
    Mission --> Window : view=
    VectorEnv --> Offscreen : view=
    Robot --> Plot : view=
```

## ▶ run

`rk.run(path, *, seed=None, inputs=None, backend=None, executable=None, verbose=False, view=None) -> Result`

Plays one scenario once and returns its result. A failed assertion gives a `Result` whose `passed` is False; an error is a run that could not be played. When the native part is built and `executable` is not given, the run happens in your process, with the same loop as `robotik-run`: same step, same timeout, same result. Else `robotik-run` plays it. In your process, a plugin that crashes stops Python too; give `executable` to keep a run in its own program.

| Argument | Meaning |
|----------|---------|
| `path` | A scenario file (`x.scenario.yaml`, `x.rl.yaml`) of a RobotIK package: a folder with a `plugin.yaml` that lists it. Looked for in the current folder, then among the packages built with RobotIK: `"HelloWorld/scenarios/reach.scenario.yaml"` works from any folder. The same rule holds for `Experiment`, `Mission`, `rl` and `Session.launch` |
| `seed` | The seed of the random draws; None takes the `seed` of the scenario file |
| `inputs` | Values of some inputs of the scenario, by name: `{"host": "Durand", "arrival": 600}`. The others take their default. True and False are written `true` and `false` |
| `backend` | Your simulator (a `Backend`), for a scenario whose physics is `backend: external` |
| `executable` | The path of `robotik-run`: the run then happens in that program. None plays it in your process when the native part is built, else looks for `robotik-run` in the folder of the environment variable `ROBOTIK_BIN`, then on the `PATH` |
| `verbose` | Print the trace of the run (what the story and each skill did); with `robotik-run`, its report too |
| `view` | A `Window` (a window drawn during the run), an `Offscreen` ([Window and Offscreen](#-window-and-offscreen)) or a `Plot` ([Plot](#-plot)); needs the native part, not with `backend` nor `executable` |

A scenario that reads camera pictures has its cameras drawn in your process, in the context of the view or of a context of the run ([Cameras](#-sensors-and-camera)); `robotik-run` (`executable`) has no OpenGL and refuses it.

Raises `ValueError` for an experiment or a factory file, or a `view` with `backend` or `executable`, `RobotikError` when the run cannot be played ([Errors](errors.md)).

## 🔁 Experiment

`rk.Experiment(path, *, seeds=None, inputs=None, backend=None, executable=None, verbose=False, jobs=None)`

Many runs, gathered in a `Report`. `path` is an experiment file (it lists its runs: no `seeds`, no `inputs`), or a scenario file with the values to try.

| Argument | Meaning |
|----------|---------|
| `seeds` | For a scenario: the seeds to play each combination with (`range(10)`); None plays it with the seed of the file |
| `inputs` | For a scenario: by name, a list (or a tuple, a range) of values to try, or one value used in every run. Every combination is played |
| `backend`, `executable`, `verbose` | As for `run`. With `verbose`, one run at a time |
| `jobs` | How many runs play at the same time: None (the default) one per core, 1 one after the other. Each run is its own simulation, so the report is the same, in the same order. The runs of a scenario play in threads of your process (or in as many `robotik-run`), those of an experiment file in `robotik-run --jobs`. With `backend`, one at a time |

| Method | Returns |
|--------|---------|
| `run()` | The `Report` of every run. A failed run does not stop the others; a combination that a constraint of the scenario refuses is not played and goes to `Report.skipped` |
| `combinations()` | The values of the inputs of each run, in the order they are played |
| `len(experiment)` | For a scenario: the number of runs (combinations × seeds). `TypeError` for an experiment file |

## 📋 Result

The result of one run. A frozen dataclass.

| Field | Meaning |
|-------|---------|
| `scenario` | The id of the scenario |
| `case` | The id of the case in the experiment; `"default"` for a scenario played alone |
| `seed` | The seed of the run |
| `inputs` | The value of each input of the scenario, as text, defaults included |
| `passed` | True when every assertion passed |
| `outcome` | Why the run ended: `"controller succeeded"`, `"timeout"`, `"stop condition"`... |
| `time` | When the run ended (s of simulated time) |
| `checks` | A `Check` for each assertion, in the order of the scenario file |
| `failures` | The checks whose verdict is `"FAIL"` (a property) |
| `metrics` | The values measured at the end, by name: `{"time": 0.27}`. None for a value without an answer |
| `story` | What the people of the story did, one line per event |
| `error` | Why the run could not be played; empty when it was played |
| `raw` | The run as `robotik-run` wrote it in its JSON report, for the other fields (`perception`, `physics`, `planner`...) |

`repr(result)` fits on one line, for a failed `assert` in pytest; `str(result)` is a summary with the failed assertions. `Result.from_json(record)` reads one run of a JSON report.

## ✅ Check

The verdict of one assertion. A frozen dataclass.

| Field | Meaning |
|-------|---------|
| `name` | The text of the assertion, or the name the scenario file gives it |
| `phase` | When it is judged: `"end"`, `"always"`, `"within"`, `"eventually"`, `"at"`, `"sequence"` |
| `verdict` | `"PENDING"` while the run cannot tell yet, then `"PASS"`, `"FAIL"`, or `"N/A"` when the assertion did not apply |
| `ok` | Whether the condition looks good now; for a pending verdict, which way the run goes |
| `detail` | The value that decided, as RobotIK writes it: `"reach.error = 0.019558"` |
| `time` | When the verdict was given (s) |
| `value`, `expected` | The value and what it had to be (`"< 0.02"`); in a report only, None and empty in an `Answer` |
| `passed`, `failed` | `verdict == "PASS"`, `verdict == "FAIL"` (properties) |

## 📚 Report

The results of several runs. A sequence of `Result`: `report[0]`, `len(report)`, `for result in report`.

| Name | Meaning |
|------|---------|
| `name` | The id of the experiment, or of the scenario played several times |
| `results` | The list of `Result`, in the order of the runs |
| `passed` | True when every run passed; False for a report without any run |
| `failures` | The runs that did not pass |
| `skipped` | The combinations of inputs that `Experiment` did not play: a constraint of the scenario refuses them |
| `save(path)` | Writes the report as JSON, in the format of `robotik-run --report` (without `skipped`) |
| `Report.load(path)` | Reads a report that `save` or `robotik-run --report` wrote |
| `to_json()`, `Report.from_json(data)` | The same, without a file |

## 🤖 Robot

`rk.Robot(model, *, floor=False, floating_base=False, view=None)`

One robot alone, simulated by MuJoCo in your process: no scenario, no other object. The clock moves only when you call `step` or `run`. A `with` block closes it.

| Argument | Meaning |
|----------|---------|
| `model` | A model id of a RobotIK pack (`"robotik.robots.generic.arm6.robot_6axis"`), or the path of a URDF file |
| `floor` | Add a floor, for a robot that walks or rolls |
| `floating_base` | The base is free (a robot that walks); False fixes it to the world (an arm) |
| `view` | A `Window` (a window), an `Offscreen` (pictures without a screen) or a `Plot` (matplotlib) that shows the robot in 3D; None: no view ([Window and Offscreen](#-window-and-offscreen), [Plot](#-plot)) |

| Name | Meaning |
|------|---------|
| `joints` | The `Joints` of the robot |
| `sensors` | The `Sensors` of the robot; a robot opened from its model alone has none ([Sensors and Camera](#-sensors-and-camera)) |
| `time` | The simulated time since the start (s) |
| `tool` | The frame of the tool (`"tool0"`): the default frame of `fk`, `ik` and `pose` |
| `step(dt=0.01, count=1)` | Advance by `count` steps of `dt` seconds. Raises `RobotikError` when `dt` is not positive, or when the backend lost the robot (the steps after it are not made) |
| `run(duration, dt=0.01)` | Advance by `duration` seconds |
| `fk(frame=None, joints=None)` | Forward kinematics: the `Pose` of `frame` in the frame of the base. `joints` (a list, or a dict by name) computes at other joint values; the robot does not move |
| `pose(frame=None)` | The `Pose` of `frame` in the world, at the measured joints |
| `ik(frame=None, position=None, orientation=None, *, seed=None, tolerance=1e-3)` | Inverse kinematics: one value per joint (in the order of `joints.names`) that puts `frame` at `position` (m, in the frame of the base) and `orientation` (quaternion w, x, y, z). `seed`: the joint values to start from. None when no solution is within `tolerance`, checked with `fk`. The robot does not move |
| `picture(width=640, height=480)` | A picture of the robot from the camera of its view: a numpy array (`height`, `width`, 3) of uint8 (bytes without numpy). `RobotikError` without a view |
| `close()` | Free the simulation; a closed robot raises `RobotikError` |

## 🦾 Joints and Joint

`robot.joints` is a mapping from name to `Joint`, in the order of the model: `robot.joints["joint2"]`, `len(robot.joints)`, `for name in robot.joints`.

| Joints | Meaning |
|--------|---------|
| `names` | The names of the joints |
| `positions`, `velocities`, `efforts` | The measured values, one per joint (rad or m; rad/s or m/s; N.m or N) |
| `targets` | The targets of the motors. Give a list (one per joint) or a dict (`{"joint2": 0.3}`: the others keep their target) |
| `hold()` | Every joint stays where it is now |
| `reached(tolerance=0.01)` | True when every joint is at its target within `tolerance` and stopped |

| Joint | Meaning |
|-------|---------|
| `name`, `position`, `velocity`, `effort` | Its name and its measured values |
| `target` | Read or set where its motor takes it |
| `limits` | A `JointLimits`: `lower`, `upper` (rad or m), `velocity`, `effort` (inf when the model gives none) |
| `prismatic` | True for a joint that slides (m), False for one that turns (rad) |
| `spin(velocity)` | Turn (or slide) at a constant speed until another command |
| `push(effort)` | Apply a constant torque (N.m) or force (N) until another command |
| `hold()` | Stay where it is now: the target becomes the measured position |
| `release()` | Stop commanding it: it moves freely (gravity, contacts) |
| `reached(tolerance=0.01)` | At its target within `tolerance`, and stopped |

## 📷 Sensors and Camera

`robot.sensors` is a mapping from name to `Sensor`, in the order of the robot file: `robot.sensors["wrist_camera"]`, `len(robot.sensors)`. A camera is a `Camera`.

| Name | Meaning |
|------|---------|
| `name` | The name of the sensor in the robot file |
| `type` | What it measures: `"camera"`, `"imu"`, `"range"`, `"force_torque"`, `"microphone"` or `"sensor"` |
| `read()` | For a `Camera`: its last picture, a numpy array (height, width, 3) of uint8 for colours, (height, width, 1) for gray, rows from the top (bytes without numpy). None when it has no picture. For the other sensors: `RobotikError`, not available yet |

A camera has a picture only when its scenario reads pictures: `perception: { fidelity: sensed }`, the default of RobotIK. A `truth` or `noisy_truth` scenario draws no camera, with or without a view, and needs no GPU ([Simulated and real sensors](https://github.com/Lecrapouille/Robotik/blob/master/doc/concepts/12-simulated-and-real-sensors.md)). RobotIK draws a camera with OpenGL after the step in which it asked for a picture, and the camera takes it at its next sample; the time and the pose of the picture are those of the world drawn. With a `Window` or an `Offscreen` as `view`, the cameras are drawn in its context. Without one (no view, or a `Plot`), the mission opens its own context without a screen and closes it with itself, as `robotik-sim --headless` does. RobotIK has one OpenGL context at a time: if another `Window` or `Offscreen` is open, give it as `view`. Step the mission in the thread that opened it.

```python
with rk.Mission.load("PickAndPlace/scenarios/pick_and_place_vision.scenario.yaml") as mission:
    mission.step(0.01, 20)
    picture = mission.robot.sensors["wrist_camera"].read()     # (240, 320, 3)
```

## 🎯 Mission

`rk.Mission.load(path, *, seed=None, view=None)`

A scenario played in your process, one step at a time: its world, its robot, its controller (behavior tree or planner), its assertions. A `with` block closes it. `view` shows it in 3D, framed as its package asks ([Window and Offscreen](#-window-and-offscreen)). A scenario that reads pictures has its robot cameras drawn ([Sensors and Camera](#-sensors-and-camera)).

| Name | Meaning |
|------|---------|
| `robot` | A `RobotView` of the robot of the scenario: `joints`, `sensors`, `fk`, `ik`, `pose`, `tool`, as for `Robot`; no `step`, the clock is the one of the mission |
| `time` | The simulated time since the reset (s) |
| `status` | The state of the controller: `"IDLE"`, `"RUNNING"`, `"SUCCESS"`, `"FAILURE"` |
| `finished` | True once the scenario ended: its controller ended, its `stop_when` held, or its `timeout` passed |
| `checks` | A `Check` for each assertion, so far |
| `step(dt=0.01, count=1)` | Advance by `count` steps, or until the end. Returns True while the scenario runs |
| `run(timeout=None, dt=0.01)` | Advance until the end (or `timeout` more seconds) and return the `Result` |
| `achieve(*goals, timeout=60)` | Give PDDL literals to the planner as its goal (`"(in red_cube box)"`), then advance until it reaches them (True) or gives up, or the time runs out (False). Needs a scenario whose controller is a planner. One `achieve` per run: the run ends when the goal is reached |
| `evaluate(condition)` | The value of a condition of RobotIK now (`"(distance robot.tool0 red_cube)"`, `"time"`, a metric); None when it has no value |
| `holds(condition)` | True when a condition holds now |
| `result()` | The `Result` so far; final once `finished` is True |
| `reset(seed=None)` | Start again: the clock at 0, the world as its file says |
| `picture(width=640, height=480)` | A picture of the scenario from the camera of its view, as for `Robot` |
| `close()` | Free the simulation |

## 🏋 rk.rl

`rk.rl.VectorEnv(path, count=8, *, threads=0, seed=0, robot=None, observe=(), reward=None, success=0.0, failure=0.0, control_period=0.05, physics_step=0.01, max_steps=200, view=None)`

`count` copies of a scenario, stepped together by C++ threads. It needs numpy. The actions command the joints of the robot directly, so the scenario must not have a controller that runs skills on these joints: `VectorEnv` refuses one with `RobotikError` (a pick and place with a planner, for example); give a scenario for learning, as `PickAndPlace/scenarios/pick_and_place.rl.yaml`. A copy whose episode ends starts again at once, with the next seed. The arrays are views on the memory of RobotIK: copy them to keep them after the next step.

| Argument | Meaning |
|----------|---------|
| `threads` | The C++ threads; 0 takes one per core |
| `seed` | The master seed: copy i, episode k plays the seed derived from (seed, i, k) |
| `robot` | The id of the robot the policy commands; None takes the only robot |
| `observe` | Conditions whose values are added to the observation, after the joint positions and speeds |
| `reward` | The reward of each step: a condition (weight 1), or a dict of conditions and weights. None: 0 |
| `success`, `failure` | Added to the reward when the scenario ends and passes, or fails |
| `control_period`, `physics_step` | The time between two actions, and the step of the physics (s) |
| `max_steps` | Actions per episode before it is cut (`truncated`); 0: the scenario alone ends it |
| `view` | A `Window`, an `Offscreen` or a `Plot` that shows copy 0, or the first copies side by side with a `grid` |

A scenario that reads pictures (`PickAndPlace/scenarios/pick_and_place_vision.rl.yaml`) has the cameras of every copy drawn, and `camera(name)` gives them. The C++ threads step the copies, then this thread draws the cameras of all of them after each `step`: a picture shows the world one action before, and its time says so. The cameras are drawn in the context of the `Window` or `Offscreen` given as `view`, else in a context of the environments; it needs a GPU. A `truth` scenario (`pick_and_place.rl.yaml`) draws no camera, and its steps use no GPU.

| Name | Meaning |
|------|---------|
| `num_envs`, `action_size`, `observation_size` | The sizes |
| `joint_names`, `action_low`, `action_high` | The joints the actions command, and their limits |
| `reset()` | Start every copy; returns the observations, shape (`num_envs`, `observation_size`) |
| `step(actions)` | `actions` of shape (`num_envs`, `action_size`): the target of each joint. Returns `observations, rewards, terminated, truncated, infos`; `infos[i]["end"]` is `"success"`, `"failure"`, `"time limit"` or `"aborted"` where an episode ended |
| `action_space`, `observation_space` | Boxes of Gymnasium (needs gymnasium) |
| `camera(name)` | What the camera `name` of the robot sees in every copy: a numpy array (`num_envs`, height, width, 3) of uint8, black for a copy without a picture yet. None while no copy has one: after `reset` and the first `step`, or always for a scenario that reads no picture (`perception: truth`) |
| `picture(width=640, height=480)` | A picture of the copies shown from the camera of the view: copy 0, or the whole grid |
| `close()` | Free the copies |

`rk.rl.Environment(path, *, render_mode=None, render_size=(640, 480), **options)` is one copy, with the API of Gymnasium: `reset(seed=None) -> (observation, info)` and `step(action) -> (observation, reward, terminated, truncated, info)`. The options are those of `VectorEnv`. It is a `gymnasium.Env` when gymnasium is installed. `render_mode="human"` opens a window that follows the steps; `render_mode="rgb_array"` makes `render()` return a picture of `render_size` (width, height). The view only watches: the episodes are the same with and without it.

## 🪟 Window and Offscreen

`rk.Window(title="RobotIK", width=1280, height=720, *, speed=None, grid=(1, 1), trail=None, trail_points=2000)` and `rk.Offscreen(*, grid=(1, 1), trail=None, trail_points=2000)`

The 3D view of RobotIK, the scene of robotik-sim without its panels. Give one as `view=` when you open a `Robot`, a `Mission` or a `VectorEnv`: RobotIK attaches it after the open, before the first step. Open it first, and step the object in the thread that opened it. Close the object or the view in any order: when the object closes, its scene leaves the view by itself.

The cameras of the robots never see the path nor the marks: they help you, not the robot.

A `Window` is a window. The object draws it by itself after its steps, at most 60 times a second. The left button of the mouse turns the camera, the right button moves it, the wheel brings it closer. When the user closes the window, the next step raises `SystemExit(0)`: the program ends; catch it to go on without the window. An `Offscreen` has no window: it needs only a GPU and EGL (Linux), for a server or a test, and the object gives pictures (`picture`).

| Name | Meaning |
|------|---------|
| `grid` | The tiles across and down. (1, 1) shows one object; a larger grid shows the first copies of a `VectorEnv` side by side, and the other objects refuse it (`ValueError`) |
| `trail`, `trail_points` | A link of the URDF of the robots (`"tool0"`) whose path the view draws, a line of one colour per robot; None: no path. A path keeps at most `trail_points` points (2 or more, else `ValueError`): a point when the frame moved by 1 mm, the oldest go first. It starts again when the object is reset |
| `set_trail(frame, points=2000)` | Change the path drawn, now and for the objects opened later; `frame=None` removes it |
| `mark(pose)` | Draw the three axes of a `Pose`, or of a position (x, y, z), in the world of the simulation (z up) until `clear_marks()`: a point you ask a robot to reach. `ValueError` for a position without 3 values |
| `clear_marks()` | Remove the axes of `mark` |
| `speed` | `Window` only. None: the steps do not wait, and a short scenario passes in a blink. A number: the steps wait so that the simulation goes this many times as fast as the clock (1.0: real time). Only the pace changes, not the run |
| `is_open` | `Window` only: False once the user closed the window |
| `draw(now)` | `Window` only: draw now, whatever the time since the last picture; `now` is the clock of the object (s) |
| `close()` | Close the window or the context |

## 📈 Plot

`rk.Plot(title="RobotIK", width=800, height=800, *, speed=None, grid=(1, 1), trail=None, trail_points=2000)`

A simple 3D view drawn by matplotlib (`pip install matplotlib`, or the extra `plot`). It needs no OpenGL: a laptop, a notebook, a remote machine. Give it as `view=` like a `Window`, to a `Robot`, a `Mission`, a `VectorEnv` or `rk.run`; it takes the same arguments. RobotIK opens the object without a view of its own. After the steps, the plot reads the bodies and their poses from the object, at most 25 times a second, and moves its lines.

It draws the links of each robot as a line, the boxes and bins of the world file as their edges, in their colour, and each person as a stick of 1.75 m, with its name. It does not draw the meshes, nor what the cameras of the robots see. With the backend Agg of matplotlib (no screen, `MPLBACKEND=Agg`), it opens no window and only gives pictures (`picture`).

| Name | Meaning |
|------|---------|
| `speed`, `grid`, `trail`, `trail_points`, `set_trail`, `mark`, `clear_marks` | As for `Window`. A grid has one 3D axes per copy |
| `is_open` | False once the user closed the figure, or after `close()` |
| `draw(now)` | Draw now, whatever the time since the last picture; `now` (s) is shown under the title |
| `close()` | Close the figure |

`ValueError` for a grid without a tile, fewer than 2 points of a path, or a `speed` that is not positive; `RobotikError` when matplotlib is missing.

## 🔌 Backend

Your simulator, as `Simulation` drives it. Derive from it, or write any class with the three methods.

| Method | Called | Returns |
|--------|--------|---------|
| `reset(run)` | before each run, with the `Run` to prepare (its seed, its inputs) | the `Snapshot` of the start: where your entities are. The default returns an empty snapshot |
| `advance()` | at each step | the `Snapshot` of your simulator after one step; its time must grow. Required |
| `apply(answer)` | after each answer of RobotIK | nothing: move the people of your simulator as `answer.actors` says. The default does nothing |

## 📸 Snapshot

What your simulator measures at one moment. A frozen dataclass; every field is optional.

| Field | Meaning |
|-------|---------|
| `time` | The time of your simulator since the reset (s); ignored at a reset |
| `poses` | Where your entities are, by id: `{"robot": Pose(...)}`. At a reset: robots, props, actors. At a step: robots only. An unknown id is ignored |
| `joints` | The joint positions of each robot: `{"robot": {"joint1": 0.3}}` (rad or m) |
| `values` | The metrics and the answers to the queries that the scenario declares (`physics.metrics`, `physics.queries`), by name |
| `said` | What your robot said since the last snapshot: a list of `Sentence`; ignored at a reset |

## 🎬 Simulation

`rk.Simulation(path, backend, *, seed=None, inputs=None, executable=None, verbose=False)`

Plays a scenario or the runs of an experiment with your backend. `run()` returns the `Report`. `rk.run(path, backend=...)` and `rk.Experiment(path, backend=...)` use it.

## 🐞 RobotikError

The error of PyRobotIK: a program not found, a file or an input value that does not load, a host that crashed, a model or a frame not found, a goal the planner refuses, the native part not built. Its message quotes the message of RobotIK. `ExternalError` derives from it.

## 🌐 pyrobotik.external

The protocol with `robotik-run --external` and `robotik-sim --external`, one step at a time ([Own the loop of your simulator](../guides/own-the-loop.md)). `Pose`, `Sentence`, `Run`, `Answer` and `ExternalError` are also in `pyrobotik`.

| Session | Meaning |
|---------|---------|
| `Session.launch(scenario, executable="robotik-run", *, options=(), timeout=30.0, quiet=False)` | Starts a host on a free port and connects. `options` go on its command line; `quiet` hides what it prints |
| `Session(host="127.0.0.1", port=7600, *, timeout=30.0)` | Connects to a host started apart (`--external 7600`) |
| `runs()` | The runs of the scenario or of the experiment, without opening any |
| `next(index=None)` | Records the run in progress and opens the next one (or the one of `index`); None when every run was played |
| `reset(*, seed=None, poses=None, joints=None, values=None)` | Starts the run again; the clock goes back to 0 |
| `step(time, *, poses=None, joints=None, values=None, said=())` | Plays the scenario up to `time` (s since the reset, always forward) |
| `conclude()` | Ends the run now: every pending assertion gets its final verdict |
| `close()` | Ends the session and waits for a launched host. A `with` block calls it |

| Type | Fields |
|------|--------|
| `Pose` | `position` (x, y, z) in m, `orientation` quaternion (w, x, y, z). `Pose.from_yaw(x, y, z, yaw)`: turned about the vertical axis |
| `Sentence` | `speaker`, `id` (for `(said speaker id)`), `text`, `to` |
| `Answer` | `time`, `actors` (by id), `said`, `log` (story lines), `checks`, `outcome` (`"running"` until the end), `passed` (None until the end), `finished` |
| `Actor` | `id`, `position` (m), `heading` (rad), `shown`, `speed` (m/s), `speech` |
| `Run` | `index`, `count`, `case`, `scenario`, `seed`, `inputs` |

## 🔧 Environment

| Variable | Meaning |
|----------|---------|
| `ROBOTIK_BIN` | The folder of the RobotIK programs: `<RobotIK>/build/linux-gcc-debug/bin`. Without it, the programs are looked for on the `PATH` |
| `ROBOTIK_DATA` | The folder of the packs of RobotIK, where `Robot` finds its models. Without it, the native part takes `share/robotik/packs` of the build it was built against |
| `ROBOTIK_DIR` | For `bindings/build.py`: the folder of RobotIK, if it is not `../Robotik` (same as `--robotik`) |
| `CXX` | For `bindings/build.py`: the C++ compiler (`g++` by default) |
