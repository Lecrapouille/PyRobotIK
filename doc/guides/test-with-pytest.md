# 🧭 Test scenarios with pytest

[⏫ Guides](README.md)

Goal: your scenarios run with your other tests, and a change of your robot program that breaks a scenario fails the build. Each test plays one run and asserts `result.passed`.

## 🪜 Steps

1. Install pytest: `pip install -e ".[test]"` in the PyRobotIK folder, or `pip install pytest`.
2. Write a test file, for example `tests/test_scenarios.py` in your project. Replace `~/Robotik` with the folder of RobotIK:

```python
from pathlib import Path

import pytest

import pyrobotik as rk

PACKAGE = Path("~/Robotik/build/linux-gcc-debug/lib/robotik/plugins/HelloWorld").expanduser()


@pytest.mark.parametrize("lesson", ["hello", "wave", "reach", "skills"])
def test_lesson(lesson):
    assert rk.run(PACKAGE / f"scenarios/{lesson}.scenario.yaml").passed


@pytest.mark.parametrize("seed", range(5))
def test_reach_with_any_seed(seed):
    result = rk.run(PACKAGE / "scenarios/reach.scenario.yaml", seed=seed)
    assert result.passed, result.failures
```

3. Run the tests with `ROBOTIK_BIN` set:

```bash
export ROBOTIK_BIN=~/Robotik/build/linux-gcc-debug/bin
python3 -m pytest tests/test_scenarios.py
```

## ✅ Result

```text
tests/test_scenarios.py .........                                        [100%]

============================== 9 passed in 0.40s ===============================
```

When a run fails, pytest prints the `Result`: its seed and its inputs to play it again, its outcome, and the names of the assertions that failed. The second argument of `assert` adds the details of each failed assertion (`result.failures`). Here, the robot of [the third tutorial](../tutorials/03-your-simulator.md#-a-run-that-fails) that never says hello:

```text
E       AssertionError: [Check(name='she answers', phase='eventually', verdict='FAIL', ok=False, detail='(said visitor hi) = 0, never true', time=2.8, value=0, expected='!= 0')]
E       assert False
E        +  where False = Result('desk_external', case='default', seed=0, passed=False, outcome='stop condition', failures=['she answers']).passed
```

## 💡 Tips

- One test per run gives one line per run in the pytest report, and `pytest -k` plays one of them. To play a whole experiment in one test, assert `rk.Experiment(path).run().passed` and print the report on failure: `assert report.passed, str(report)`.
- In a CI, build RobotIK in a step before the tests, and set `ROBOTIK_BIN` there. Skip the tests when RobotIK is missing with a fixture that calls `pytest.skip`, as [tests/conftest.py](../../tests/conftest.py) of PyRobotIK does.
- A scenario for another simulator needs your backend: `rk.run(path, backend=MySimulator())`. Keep the simulator headless in a CI.

## 🔗 See also

- [Many runs in one call](../tutorials/02-many-runs.md): inputs, seeds, reports.
- [Play a failed run again](replay-a-failed-run.md): once a test fails.
