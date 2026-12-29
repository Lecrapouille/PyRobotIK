# 🧭 Play a failed run again

[⏫ Guides](README.md)

Goal: one run of many failed. You find it in the report, you play it again alone with the trace of RobotIK, you fix your program, and you check that the same run now passes. A run is known by its scenario, its seed and the values of its inputs: the same three play the same run again ([The seed](../tutorials/02-play-a-scenario.md#-the-seed)).

## 🪜 Steps

The example of this page is the scenario of [the sixth tutorial](../tutorials/06-your-simulator.md), played by the robot that never says hello (`Silent`), with the seeds 1 and 2. The steps are the same for any scenario; without a backend, leave out the `backend` argument.

1. Keep the report of the runs. Save it when you play them, or read the one you saved:

```python
import pyrobotik as rk

report = rk.Experiment(scenario, backend=Silent(), seeds=[1, 2]).run()
report.save("greeting.report.json")
...
report = rk.Report.load("greeting.report.json")
```

2. List the runs that failed. The representation of a `Result` gives what you need to play it again:

```python
for result in report.failures:
    print(repr(result))
```

```text
Result('desk_external', case='default', seed=1, passed=False, outcome='stop condition', failures=['she answers'])
Result('desk_external', case='default', seed=2, passed=False, outcome='stop condition', failures=['she answers'])
```

3. Play one of them again with its seed and its inputs. `verbose=True` prints the trace of RobotIK: what the story, the skills and the assertions did, and when.

```python
failed = report.failures[0]
again = rk.run(scenario, backend=Silent(), seed=failed.seed, inputs=failed.inputs, verbose=True)
```

```text
  story  2.00 s go: started
  story  2.80 s go: done
[FAIL] default seed=1
[FAIL] she answers  ((said visitor hi) = 0, never true)
[PASS] she reaches the desk  ((at visitor at_desk 0.15) = 1)
```

The trace tells the story: the visitor walked to the desk at 2 s, but the event `answer` never started, because the robot never said hello. Read the failed assertions too: `again.failures`.

4. Fix your program, then play the same run again until `again.passed` is True. Then play the whole report again to check that the fix broke no other run.

## 💡 Tips

- A scenario played with a backend is played again with the same backend. Your simulator must draw its own random values from `run.seed` in `Backend.reset`, or the run is not the same.
- For an experiment file, RobotIK plays the failed runs of a saved report on its command line: `robotik-run x.experiment.yaml --only-failed greeting.report.json` ([experiment file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/08-experiment-file.md)). The case of a `Result` names the case of the experiment.
- `robotik-sim scenario.yaml` shows a run in 3D, with the seed of the scenario file and the defaults of its inputs. It has no `--seed` and no `--input` yet: to watch one variant, write it in a copy of the scenario file.

## 🔗 See also

- [Test scenarios with pytest](test-with-pytest.md): a failed test prints the `Result` with its seed and its inputs.
- [Errors](../reference/errors.md): when the run cannot be played at all.
