# 📖 API

[⏫ Reference](README.md)

Every public name of PyRobotIK. Import them from `pyrobotik` (`import pyrobotik as rk`), and the session from `pyrobotik.external`. `help(rk.run)` in Python gives the same text as the docstrings. Times are in seconds, distances in metres, angles in radians.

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

## ▶ run

`rk.run(path, *, seed=None, inputs=None, backend=None, executable=None, verbose=False) -> Result`

Plays one scenario once and returns its result. A failed assertion gives a `Result` whose `passed` is False; an error is a run that could not be played.

| Argument | Meaning |
|----------|---------|
| `path` | A scenario file (`x.scenario.yaml`, `x.rl.yaml`) of a RobotIK package: a folder with a `plugin.yaml` that lists it |
| `seed` | The seed of the random draws; None takes the `seed` of the scenario file |
| `inputs` | Values of some inputs of the scenario, by name: `{"host": "Durand", "arrival": 600}`. The others take their default. True and False are written `true` and `false` |
| `backend` | Your simulator (a `Backend`), for a scenario whose physics is `backend: external` |
| `executable` | The path of `robotik-run`; None looks in the folder of the environment variable `ROBOTIK_BIN`, then on the `PATH` |
| `verbose` | Print what `robotik-run` prints: its report and its trace |

Raises `ValueError` for an experiment or a factory file, `RobotikError` when the run cannot be played ([Errors](errors.md)).

## 🔁 Experiment

`rk.Experiment(path, *, seeds=None, inputs=None, backend=None, executable=None, verbose=False)`

Many runs, gathered in a `Report`. `path` is an experiment file (it lists its runs: no `seeds`, no `inputs`), or a scenario file with the values to try.

| Argument | Meaning |
|----------|---------|
| `seeds` | For a scenario: the seeds to play each combination with (`range(10)`); None plays it with the seed of the file |
| `inputs` | For a scenario: by name, a list (or a tuple, a range) of values to try, or one value used in every run. Every combination is played |
| `backend`, `executable`, `verbose` | As for `run` |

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

The error of PyRobotIK: a program not found, a file or an input value that does not load, a host that crashed. Its message quotes the message of RobotIK. `ExternalError` derives from it.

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
