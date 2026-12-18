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

The RobotIK messages of a scenario that does not load (an unknown key, a condition with a typo) say "did you mean": the [scenario file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/scenario-file.md) page of RobotIK describes the keys.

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
