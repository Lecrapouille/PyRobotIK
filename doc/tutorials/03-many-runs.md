# 🎓 Many runs in one call

[⏫ Tutorials](README.md)

One run that passes proves little. The visitor may come early or late, say her name or not; the cube may lie 2 cm to the left. A robot program is good when it passes in all these variants. In this tutorial, you play many runs in one call and you read their **report**. You need the setup of [the second tutorial](02-play-a-scenario.md): Python started in the plugins folder of RobotIK.

## 📋 An experiment file

RobotIK lists the runs to play in an **experiment** file. HelloWorld has one, `HelloWorld/experiments/hello.experiment.yaml`. It plays three **cases** (`wave`, `skills`, and `skills` with a fault of the arm), each with the seeds 1 and 2:

```yaml
experiment:
  id: hello_experiment
  seeds: [1, 2]
  cases:
    - id: wave
      scenario: scenarios/wave.scenario.yaml
    - id: skills
      scenario: scenarios/skills.scenario.yaml
    - id: skills_arm_fault
      scenario: scenarios/skills.scenario.yaml
      controller: { behavior_tree: scenarios/skills_retry.bt.yaml }
      setup:
        - inject_fault: { resource: arm, at: 1.0, action: disable }
        - inject_fault: { resource: arm, at: 2.0, action: restore }
```

Play it with `Experiment`:

```python
>>> import pyrobotik as rk
>>> report = rk.Experiment("HelloWorld/experiments/hello.experiment.yaml").run()
>>> print(report)
[PASS] wave seed=1 controller succeeded at 6 s
[PASS] wave seed=2 controller succeeded at 6 s
[PASS] skills seed=1 controller succeeded at 5.6 s
[PASS] skills seed=2 controller succeeded at 5.6 s
[PASS] skills_arm_fault seed=1 controller succeeded at 7.28 s
[PASS] skills_arm_fault seed=2 controller succeeded at 7.28 s
hello_experiment: 6/6 runs passed
```

A `Report` is a list of `Result`, one for each run: loop over it, index it, take its `len`. `report.passed` is True when every run passed, and `report.failures` lists the runs that did not. The run with the fault took 7.28 s instead of 5.6 s: the behavior tree of that case tried Wave again until the arm came back. The [experiment file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/08-experiment-file.md) page of RobotIK describes the other keys.

## 🎛 The inputs of a scenario

A scenario can name what changes from one run to the next: its **inputs**. The Reception package of RobotIK has a robot at a desk that checks visitors in. Its scenario `Reception/scenarios/check_in.scenario.yaml` declares five inputs:

```yaml
  inputs:
    arrival:    { range: [-1200, 1800], step: 600 }   # s from the meeting (10:00)
    says_first: { one_of: [all, name, nothing] }
    host:       { one_of: [Martin, Durand] }     # the agenda knows Ms Martin only
    answers:    { one_of: [true, false] }        # she answers the questions
    hearing:    { one_of: [meaning, text] }      # what the microphone gives
  constraints:
    # She says everything at once: the answers do not change the run.
    - (implies (input says_first all) (input answers true))
```

An input not given takes its default: the first value of a `one_of`, the minimum of a `range`. To play one variant, give the values to `rk.run`:

```python
>>> rk.run("Reception/scenarios/check_in.scenario.yaml", inputs={"host": "Durand", "arrival": 600})
Result('check_in', case='default', seed=1, answers='true', arrival='600', hearing='meaning', host='Durand', says_first='all', passed=True, outcome='stop condition')
```

## 🧮 Every combination

To try every combination of some inputs, give `Experiment` a scenario and, for each input, the list of its values:

```python
>>> report = rk.Experiment("Reception/scenarios/check_in.scenario.yaml",
...                        inputs={"says_first": ["all", "name", "nothing"], "answers": [True, False]}).run()
>>> report
Report('check_in', runs=5, passed=True, failures=0, skipped=1)
>>> print(report)
[PASS] default seed=1 answers=true arrival=-1200 hearing=meaning host=Martin says_first=all stop condition at 17.41 s
[PASS] default seed=1 answers=true arrival=-1200 hearing=meaning host=Martin says_first=name stop condition at 18.62 s
[PASS] default seed=1 answers=false arrival=-1200 hearing=meaning host=Martin says_first=name stop condition at 25.56 s
[PASS] default seed=1 answers=true arrival=-1200 hearing=meaning host=Martin says_first=nothing stop condition at 20.03 s
[PASS] default seed=1 answers=false arrival=-1200 hearing=meaning host=Martin says_first=nothing stop condition at 24.56 s
check_in: 5/5 runs passed (1 combination skipped: a constraint refuses it)
```

Three values times two values make six combinations, but only five runs. The constraint of the scenario says that a visitor who says everything at once has nothing left to answer: the combination `says_first=all, answers=false` does not exist. `report.skipped` lists it:

```python
>>> report.skipped
[{'says_first': 'all', 'answers': 'false'}]
```

Each result shows the value of every input, defaults included: `arrival=-1200` is the minimum of its range. A Python boolean becomes `true` or `false`, as in the YAML file.

Add `seeds` to play each combination with several seeds. The number of runs is the product of the counts: `len()` tells it before you play anything.

```python
>>> experiment = rk.Experiment("Reception/scenarios/check_in.scenario.yaml",
...                            inputs={"host": ["Martin", "Durand"], "arrival": [-600, 0, 600]},
...                            seeds=range(10))
>>> len(experiment)
60
```

The runs are played one after the other. With many inputs, the product grows fast: five inputs of three values make 243 combinations. An experiment file of RobotIK can choose fewer runs that still try every pair of values (`generate: { strategy: pairwise }`, see `Reception/experiments/reception.experiment.yaml`).

## 💾 Keep the report

Save the report to compare it with the next version of your robot program, or to share it:

```python
>>> report.save("check_in.report.json")
>>> again = rk.Report.load("check_in.report.json")
>>> len(again), again.passed
(5, True)
```

The file has the format of `robotik-run --report`: the RobotIK tools read it too. `Report.skipped` is not written in it.

## 🧪 Try

Play `Reception/scenarios/check_in.scenario.yaml` with `hearing` set to `meaning` and to `text`, and compare the time of the runs with `[result.time for result in report]` (17.41 s and 29.16 s). With `text`, the robot gets the words of the visitor without their meaning, and the check-in takes longer.

## 🔗 Next

`rk.run` and `Experiment` give the verdict at the end of a run. Next: [A mission that plans](04-a-mission-that-plans.md), to follow a run while it happens and give goals to the robot.
