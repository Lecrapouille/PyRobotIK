# 📖 Errors

[⏫ Reference](README.md)

The messages that PyRobotIK and RobotIK give, their cause and their fix. A failed assertion is not in this list: it is not an error, and the `Result` says it (`passed` is False, `failures` lists the assertions). The messages are copied from real runs.

`RobotikError` is the error of PyRobotIK; `ExternalError`, the error of a session with a host, derives from it. Catch `rk.RobotikError` to catch both.

## 🔍 Finding RobotIK

| Message | Cause | Fix |
|---------|-------|-----|
| `RobotikError: robotik-run not found: build RobotIK (make in its folder), then set ROBOTIK_BIN to its folder of programs (...) or put it on the PATH` | `ROBOTIK_BIN` is not set, and `robotik-run` is not on the `PATH` | Build RobotIK, then `export ROBOTIK_BIN=<RobotIK>/build/linux-gcc-debug/bin` |
| `RobotikError: robotik-run not found in ROBOTIK_BIN=/nowhere: build RobotIK (make in its folder)` | `ROBOTIK_BIN` names a folder without `robotik-run` | Check the folder; build RobotIK |
| `RobotikError: /opt/robotik-run not found: give the path of a RobotIK program` | The `executable` argument names no program | Give the path of `robotik-run`, or leave the argument out |

## 📄 Loading a file

When RobotIK refuses a file, `robotik-run` exits with code 1, and the `RobotikError` quotes its message.

| Message | Cause | Fix |
|---------|-------|-----|
| `nope.scenario.yaml: scenario is not in a plugin package` | The file is not listed in the `plugin.yaml` of a package, or the path is wrong | Check the path; list the file in the `scenarios.entries` of its `plugin.yaml` |
| `...check_in.scenario.yaml: input 'host' = 'Nobody': not one of Martin, Durand` | A value that the input of the scenario does not allow | Give one of the listed values |
| `...check_in.scenario.yaml: the inputs (answers=false, ...) break the constraint '(implies (input says_first all) (input answers true))'` | The values of the inputs break a `constraints` line of the scenario: this variant does not exist | Choose other values. `Experiment` skips such a combination by itself (`Report.skipped`) |
| `ValueError: x.experiment.yaml: run() plays one scenario: use Experiment(path).run() for an experiment` | `rk.run` was given an experiment file | `rk.Experiment(path).run()` |
| `ValueError: ...desk_external.experiment.yaml: an experiment file lists its runs: give seeds and inputs to a scenario, or change the experiment file` | `Experiment` was given `seeds` or `inputs` with an experiment file | Give them with a scenario file, or write them in the experiment file |
| `ValueError: x.factory.yaml: a factory has no report yet: play it with robotik-run` | A factory file | Play it on the command line: `robotik-run x.factory.yaml` |

The RobotIK messages of a scenario that does not load (an unknown key, a condition with a typo) say "did you mean": the [scenario file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/04-scenario-file.md) page of RobotIK describes the keys.

## 🤖 Robot, Mission and rl

These names run RobotIK in your process, through the native part of PyRobotIK.

| Message | Cause | Fix |
|---------|-------|-----|
| `RobotikError: the C interface of RobotIK (librobotik-c.so) is not found: build RobotIK, then run `python3 bindings/build.py` in the PyRobotIK folder (...)` | `bindings/build.py` was never run, and `ROBOTIK_BIN` is not set | Run `python3 bindings/build.py` |
| `RobotikError: .../librobotik-c.so has version 2 of the C interface, this PyRobotIK needs version 1: ...` | RobotIK and PyRobotIK come from different releases | Use the RobotIK and PyRobotIK of the same release |
| `RobotikError: step: the backend lost the robot (link lost)` | The driver of the robot lost its link: the motors are in their safe state | Find why in the message; MuJoCo never says it |
| `RobotikError: Robot('robotik.robots.generic.arm6.nope'): robotik.robots.generic.arm6.nope: Pack 'robotik.robots.generic.arm6' has no model 'nope'` | The model id names no model of the pack | Check the id, or give the path of a URDF file |
| `RobotikError: fk('hand'): Unknown Pinocchio frame: hand` | The robot has no frame of this name (same for `ik` and `pose`) | Give a frame of its URDF file; `robot.tool` is the tool frame |
| `KeyError: "no joint 'joint9': the joints are joint1, joint2, joint3, joint4, joint5, joint6"` | A joint name that the robot does not have | Take a name of `robot.joints.names` |
| `ValueError: 2 targets for 6 joints (joint1, joint2, joint3, joint4, joint5, joint6)` | A list of targets that does not give one per joint | Give one target per joint, or a dict for some joints |
| `RobotikError: the robot is closed` | A call after `close()` or after the `with` block | Open the robot again |
| `RobotikError: Mission.load('PickAndPlace/scenarios/nope.scenario.yaml'): PickAndPlace/scenarios/nope.scenario.yaml: scenario is not in a plugin package` | The scenario file is not found, or not listed by a package | As for `rk.run`: check the path and the `plugin.yaml` |
| `RobotikError: achieve: the scenario has no planner (controller: { planner: { domain: ... } }): achieve() needs its PDDL domain` | `achieve` on a scenario whose controller is a behavior tree | Use a scenario with a PDDL planner, or `run()` to play the tree |
| `RobotikError: achieve: the planner setup has 1 problem(s): - planner.goal: (holding gripper red_cube): expects 1 argument(s)` | A goal that does not fit the predicates of the domain | Read the predicates in the `.domain.pddl` file: `(holding red_cube)` |
| `RobotikError: achieve: the planner setup has 1 problem(s): - planner.goal: (in blue_cube box): 'blue_cube' is neither an entity with a kind nor a constant` | A goal about an object that the world does not have | Take an object of the world file |
| `RobotikError: achieve: the run ended at 3.67 s (controller succeeded): call reset() to start again` | A second `achieve` after the run ended (it ends when the goal is reached) | `mission.reset()`, then `achieve` |
| `RobotikError: evaluate('(distanse robot.tool0 red_cube)'): condition '(distanse robot.tool0 red_cube)': column 2: unknown operator or query 'distanse' (did you mean 'distance'?)` | A condition that does not compile (same for `holds`, and for the `observe` and `reward` of `rl`) | Fix the condition; the [conditions](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/04-scenario-file.md#-conditions) are those of the assertions |

`ik` that returns None is not an error: no joint values put the frame at the target (out of reach). An error in the C++ of RobotIK that is not caught stops Python: test a new scenario with `rk.run` first, which runs it in another process.

## 🌐 Your simulator and RobotIK

A message that RobotIK refuses changes nothing: the session stays usable. The number in brackets is the JSON-RPC error code.

| Message | Cause | Fix |
|---------|-------|-----|
| `ExternalError: RobotIK refused step (-32602): the time must move forward: 0 s after 0 s` | The time of a snapshot (or of `Session.step`) did not grow | Advance the clock of your simulator at each step |
| `ExternalError: RobotIK refused step (-32602): value 'undeclared': no metric nor query of physics.metrics and physics.queries` | A value that the scenario does not declare | Declare it in `physics.metrics` or `physics.queries` of the scenario, or fix its name |
| `ExternalError: RobotIK refused step (-32602): 'visitor' is an actor: the story moves it` | A step sent the pose of an actor | Send the poses of the actors at the reset only; at a step, send the robots |
| `ExternalError: RobotIK refused next (-32602): no run of index 5: there are 1 runs` | `Session.next(index)` with an index out of the runs | Take an index of `Session.runs()` |
| `ExternalError: no RobotIK host listens on 127.0.0.1:7699` | `Session(host, port)` found no host on this port | Start the host with `--external 7699` first, or use `Session.launch` |
| `ExternalError: robotik-run crashed (SIGKILL)` | The host stopped in the middle of the session | Read its last messages: above in the terminal, or quoted in the error with `quiet=True` |
| `NotImplementedError: write the advance() method of your Backend: move your simulator by one step` | A `Backend` without `advance` | Write `advance`: it returns a `Snapshot` |
