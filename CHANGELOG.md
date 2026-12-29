# Changelog

## Unreleased

### Breaking

- `pyrobotik.Simulation` is removed: it did what `run` and `Experiment` do with a `backend`. Write `rk.run(path, backend=MySimulator())` for one scenario, and `rk.Experiment(path, backend=MySimulator()).run()` for a report.
- `pyrobotik.Mission.load(path)` is removed: write `rk.Mission(path)`, with the same arguments (`seed`, `view`). A mission now opens as a `Robot` and a `VectorEnv` do.
- `cameras=` is removed from `pyrobotik.Window` and `pyrobotik.Offscreen`: a view only watches, so the run is the same with and without it. Remove the argument: write `rk.Window("pick")` where you wrote `rk.Window("pick", cameras=False)`. The scenario chooses whether the cameras of its robots see (see "Added"), not the view that watches. It needs the C interface of RobotIK version 3: build RobotIK again, then `python3 bindings/build.py`.
- A scenario of RobotIK that reads camera pictures (`perception: { fidelity: sensed }`, the default) no longer falls back on the truth without a view: RobotIK removed `perception.blind`. `Mission`, `rk.run` and `rl.VectorEnv` then draw its cameras in the context of the view, or in a context without a screen of their own; a computer without a GPU gets a `RobotikError`. Write `perception: { fidelity: truth }` in a scenario whose cameras are not under test: it draws no camera and needs no GPU. RobotIK commit 33f6ae4e or later.
- `pyrobotik.Viewer` is renamed `pyrobotik.Window`: it is a window, and "viewer" sounded like an application. Same arguments, same behaviour: write `rk.Window("pick", speed=1.0)` where you wrote `rk.Viewer("pick", speed=1.0)`. `Viewer` was in no release.

### Added

- A scenario or an experiment is found by its name in a package of the RobotIK build, from any folder: `rk.run("HelloWorld/scenarios/reach.scenario.yaml")`. A file of the current folder wins. It works for `run`, `Experiment`, `Mission`, `rl` and `external.Session.launch`.
- `Experiment(jobs=None)`: the runs play at the same time, one per core by default (`jobs=1`: one after the other). The report is the same, in the same order. The runs of a scenario play in threads of the process; those of an experiment file in `robotik-run --jobs` (RobotIK). The 60 runs of `examples/03_play_scenarios.py` take 6 s instead of 42 s on 16 cores. With a `backend` or `verbose`, one run at a time.
- The robot cameras of a scenario that reads pictures (`perception: { fidelity: sensed }`) are drawn with OpenGL by `Mission`, `rk.run` and `rl.VectorEnv`: in the context of the `Window` or `Offscreen` given as `view`, or in a context without a screen of their own, opened only when the scenario needs it. The scenario chooses, never the view. `robot.sensors` gives the sensors of a robot by name (`Sensors`, `Sensor`); `robot.sensors["wrist_camera"].read()` gives the last picture of a `Camera` as a numpy array. `env.camera("wrist_camera")` gives the pictures of every copy of a `VectorEnv`, shape (num_envs, height, width, 3): the C++ threads step the copies, then the calling thread draws all their cameras after each `step`, in one OpenGL context. A picture shows the world one step before, and its time says so. Reading the other sensors is future work. It needs the C interface of RobotIK version 4 (`rk_sensors`, `rk_camera_frame`, `rk_pool_camera_frame`, `rkv_eyes`).
- `pyrobotik.Plot`: a simple 3D view drawn by matplotlib, given as `view=` like a `Window` to a `Robot`, a `Mission`, a `rl.VectorEnv` (with a `grid`) or `rk.run`, with the same arguments (`speed`, `trail`, `mark`). It draws the links of the robots, the boxes and bins, and the people; no OpenGL is needed, and with the backend Agg it gives pictures without a screen. Extra `plot` (matplotlib). It reads the scene of the object through the C interface of RobotIK version 2 (`rk_scene_bodies`, `rk_scene_poses`): build RobotIK again, then `python3 bindings/build.py`. `examples/01`, `02`, `03` and `05` take `--plot`.
- `pyrobotik.Window`: a window of RobotIK that shows a `Robot`, a `Mission` or the copy 0 of a `rl.VectorEnv`, given as `view=` when the object opens. It draws itself after the steps, at most 60 times a second; `speed` paces the steps on the wall clock. When the user closes the window (or the figure of a `Plot`), the next step raises `SystemExit(0)`: the program ends without a message, and `rk.run` stops its run (C interface of RobotIK version 5). `pyrobotik.Offscreen`: the same view without a screen (EGL). The view only watches: the run is the same with and without it.
- `picture(width, height)` on `Robot`, `Mission` and `rl.VectorEnv`: a numpy array (height, width, 3) of uint8.
- `rl.Environment(render_mode="human" | "rgb_array", render_size=(w, h))` and `render()`, as Gymnasium asks.
- `Mission.time` reads the clock of the simulation.
- `rk.run` plays the scenario in the Python process when the native part is built (`rk_run` of RobotIK, the loop of robotik-run): no subprocess, no temporary file. `executable=` still plays it with robotik-run. `rk.run(view=...)` shows the run in 3D. An `Experiment` of a scenario with seeds and inputs runs its runs in the process too; an experiment file stays a robotik-run subprocess.
- `grid=(columns, rows)` on `Window` and `Offscreen`: a `VectorEnv` shows its first copies side by side, one per tile, and `picture()` gives the whole grid. Other objects refuse a grid of more than one tile. `examples/05_rl_random_search.py --gui` shows 16 copies while they learn.
- `trail="tool0"` on `Window` and `Offscreen`, and `set_trail`: the view draws the path of a frame of each robot as a line. `mark(pose)` and `clear_marks()` draw the axes of a point. The cameras of the robots never see them. `examples/01_drive_robot.py --gui` draws the path of the tool and the target of `ik`.
- Guide: Watch a robot in 3D.

### Changed

- A view of RobotIK (`Window`, `Offscreen`) is attached to the object after the open, and its scene leaves the view by itself when the object closes: PyRobotIK no longer calls `rkv_detach`, and an object opened after another one starts again at the first tile. An `rl.VectorEnv` of a sensed scenario opens once with a `Window` or an `Offscreen` (it was opened a second time with the eyes of the view); a `truth` pool still uses no GPU. RobotIK commit 6c7f528f or later; the C interface stays version 5.

### Removed

- The examples `01a`, `01b`, `02a`, `02b`, `05a`, `05b` and `examples/_view3d.py` (matplotlib, `--save`): `01_drive_robot.py`, `02_plan_mission.py` and `05_rl_random_search.py` take `--gui` and show the window of RobotIK.

## 0.3.0

### Added

- A native part: `bindings/robotik_c.cpp`, a C API over the libraries of RobotIK, built by `python3 bindings/build.py` and loaded with ctypes. It runs RobotIK in the Python process. PyRobotIK refuses it when RobotIK was built after it.
- `pyrobotik.Robot`: one robot simulated by MuJoCo. `joints` (`Joints`, `Joint`, `JointLimits`): positions, velocities, efforts, targets, `spin`, `push`, `hold`, `release`, `reached`. `step`, `run`, `fk`, `pose`, `ik` (checked with `fk`: None when out of reach).
- `pyrobotik.Mission`: a scenario stepped from Python. `achieve` gives PDDL goals to its planner; `evaluate` and `holds` read conditions of RobotIK; `run` returns the `Result`; `robot` is a `RobotView` with the joints and the kinematics.
- `pyrobotik.rl.VectorEnv`: many copies of a scenario stepped together by C++ threads, with numpy arrays; `pyrobotik.rl.Environment`: one copy, a `gymnasium.Env` when gymnasium is installed. Extra `rl` (numpy, gymnasium).
- `rk.run` finds `robotik-run` in the build the native part was built against, when `ROBOTIK_BIN` is not set and it is not on the `PATH`.
- Tutorials: Drive a robot, A mission that plans, Reinforcement learning. `examples/rl_random_search.py`. The tutorials are numbered again (1 to 6).

## 0.2.0

### Added

- `pyrobotik.run(path, seed=, inputs=, backend=)` plays a scenario and returns a `Result`: its verdict, the `Check` of each assertion, its metrics, its story.
- `pyrobotik.Experiment` plays an experiment file, or every combination of the inputs and seeds of a scenario, and returns a `Report`. A combination that a constraint of the scenario refuses goes to `Report.skipped`.
- `Report.save` and `Report.load` read and write the JSON report of `robotik-run --report`.
- `pyrobotik.Backend`, `Snapshot` and `Simulation` play a scenario with another simulator: write three methods, PyRobotIK runs the loop.
- `RobotikError`; `ExternalError` derives from it.
- The programs of RobotIK are found in the folder of the environment variable `ROBOTIK_BIN`, then on the `PATH`. `Session.launch` uses the same search.
- `Session.launch(..., quiet=True)` hides what the host prints and quotes its error messages in the `ExternalError`.
- `Check` has `value`, `expected`, `passed` and `failed`. `Actor.position` holds floats.
- The documentation is sorted as tutorials, guides, concepts and reference (doc/README.md).

### Breaking

- `pyrobotik.external.Pose.message()` is removed. It wrote a pose as the JSON-RPC protocol does, which is a detail of `Session`: give a `Pose` to `Session.reset` and `Session.step`, they write it.

## 0.1.0

- `pyrobotik.external`: `Session` plays a scenario or the runs of an experiment with another simulator (JSON-RPC 2.0 over TCP).
