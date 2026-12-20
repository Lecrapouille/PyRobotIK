# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Tests against a built RobotIK (skipped without it): the scenarios of HelloWorld and Reception, the desk_external
scenario of the RobotIK tests played by a pretend simulator, and the examples of the docstrings."""

import doctest
import importlib

import pytest

import pyrobotik as rk
import pyrobotik
import pyrobotik.external
from pyrobotik import _native
Desk = importlib.import_module("06_desk_bridge").Desk


def test_run_plays_a_scenario(plugins):
    result = rk.run(plugins / "HelloWorld/scenarios/reach.scenario.yaml", seed=3)
    assert result.passed and result.seed == 3 and result.outcome == "controller succeeded"
    assert any(check.name == "(< reach.error 0.02)" and check.passed for check in result.checks)


def test_run_in_this_process_is_the_run_of_robotik_run(plugins, robotik_bin):
    # The same seed and inputs give the same verdicts, checks and metrics in both ways.
    scenario = plugins / "Reception/scenarios/check_in.scenario.yaml"
    choice = {"seed": 4, "inputs": {"host": "Durand", "arrival": 600}}
    here = rk.run(scenario, **choice)
    there = rk.run(scenario, executable=robotik_bin / "robotik-run", **choice)
    assert (here.passed, here.seed, here.outcome, here.inputs) == (there.passed, there.seed, there.outcome, there.inputs)
    assert [(c.name, c.passed) for c in here.checks] == [(c.name, c.passed) for c in there.checks]
    assert here.time == there.time and here.metrics == there.metrics


def test_run_gives_the_inputs(plugins):
    result = rk.run(plugins / "Reception/scenarios/check_in.scenario.yaml", inputs={"host": "Durand", "arrival": 600})
    assert result.inputs["host"] == "Durand" and result.inputs["arrival"] == "600" and result.passed


def test_a_wrong_input_quotes_robotik(plugins):
    with pytest.raises(rk.RobotikError, match="'Nobody': not one of Martin, Durand"):
        rk.run(plugins / "Reception/scenarios/check_in.scenario.yaml", inputs={"host": "Nobody"})


def test_a_file_out_of_a_package_quotes_robotik(robotik_bin, tmp_path):
    scenario = tmp_path / "lost.scenario.yaml"
    scenario.write_text("scenario: { id: lost }\n")
    with pytest.raises(rk.RobotikError, match="not in a plugin package"):
        rk.run(scenario)


def test_an_experiment_file_is_played(plugins, tmp_path):
    report = rk.Experiment(plugins / "HelloWorld/experiments/hello.experiment.yaml").run()
    assert report.name == "hello_experiment" and report.passed and len(report) == 6
    assert [result.case for result in report][::2] == ["wave", "skills", "skills_arm_fault"]
    report.save(tmp_path / "hello.json")
    assert rk.Report.load(tmp_path / "hello.json")[5].case == "skills_arm_fault"


def test_an_experiment_of_a_scenario_plays_every_combination(plugins):
    experiment = rk.Experiment(plugins / "Reception/scenarios/check_in.scenario.yaml",
                               inputs={"host": ["Martin", "Durand"]}, seeds=[1, 2])
    report = experiment.run()
    assert report.name == "check_in" and len(report) == len(experiment) == 4
    assert [(r.inputs["host"], r.seed) for r in report] == [("Martin", 1), ("Martin", 2), ("Durand", 1), ("Durand", 2)]


def test_runs_played_at_the_same_time_give_the_same_report(plugins):
    # Every combination of a constraint: (implies (input says_first all) (input answers true)) skips one.
    sweep = {"inputs": {"says_first": ["all", "name"], "answers": [True, False]}, "seeds": range(3)}
    scenario = plugins / "Reception/scenarios/check_in.scenario.yaml"
    alone = rk.Experiment(scenario, jobs=1, **sweep).run()
    together = rk.Experiment(scenario, jobs=4, **sweep).run()
    same = [(r.inputs, r.seed, r.passed, r.outcome, r.time) for r in alone]
    assert [(r.inputs, r.seed, r.passed, r.outcome, r.time) for r in together] == same and len(same) == 9
    assert together.skipped == alone.skipped == [{"says_first": "all", "answers": "false"}]
    # An experiment file: robotik-run --jobs.
    hello = plugins / "HelloWorld/experiments/hello.experiment.yaml"
    assert [(r.case, r.seed, r.passed) for r in rk.Experiment(hello, jobs=3).run()] == \
        [(r.case, r.seed, r.passed) for r in rk.Experiment(hello, jobs=1).run()]


def test_a_simulation_plays_a_scenario_with_a_backend(desk):
    result = rk.run(desk / "scenarios/desk_external.scenario.yaml", backend=Desk(), seed=4)
    assert result.passed and result.seed == 4 and result.outcome == "stop condition"
    assert [check.name for check in result.checks] == ["she answers", "she reaches the desk"]


def test_a_simulation_plays_every_run_of_an_experiment(desk):
    report = rk.Experiment(desk / "experiments/desk_external.experiment.yaml", backend=Desk()).run()
    assert report.passed and [result.seed for result in report] == [1, 2]


class Silent(Desk):
    """The pretend simulator, with a robot that never says hello: the visitor never answers."""

    def advance(self):
        now = super().advance()
        return rk.Snapshot(time=now.time, poses=now.poses, values=now.values)


def test_a_failed_assertion_is_a_result_not_an_error(desk):
    result = rk.run(desk / "scenarios/desk_external.scenario.yaml", backend=Silent())
    assert not result.passed and [check.name for check in result.failures] == ["she answers"]


class Stuck(Desk):
    """A simulator whose clock does not move."""

    def advance(self):
        return rk.Snapshot(time=0.0)


def test_a_snapshot_refused_by_robotik_raises(desk):
    with pytest.raises(rk.ExternalError, match="refused step"):
        rk.run(desk / "scenarios/desk_external.scenario.yaml", backend=Stuck())


def test_the_session_script_still_passes(robotik_bin, desk):
    import test_external_session

    test_external_session.main(str(robotik_bin / "robotik-run"), str(desk / "scenarios/desk_external.scenario.yaml"),
                               str(desk / "experiments/desk_external.experiment.yaml"))


NATIVE = _native.available()


@pytest.mark.parametrize("module", [pyrobotik, pyrobotik.external, "pyrobotik.rl"],
                         ids=lambda module: getattr(module, "__name__", module))
def test_the_examples_of_the_docstrings_run(module, plugins, desk, tmp_path, monkeypatch):
    # The examples name the packages as a reader who works next to them does.
    (tmp_path / "HelloWorld").symlink_to(plugins / "HelloWorld")
    (tmp_path / "Reception").symlink_to(plugins / "Reception")
    (tmp_path / "PickAndPlace").symlink_to(plugins / "PickAndPlace")
    (tmp_path / "scenarios_only").symlink_to(desk)
    monkeypatch.chdir(tmp_path)
    if module == "pyrobotik.rl":
        if not NATIVE:
            pytest.skip("the native part is not built (bindings/build.py)")
        pytest.importorskip("numpy")
        module = importlib.import_module(module)
    elif module is pyrobotik and not NATIVE:
        pytest.skip("the native part is not built (bindings/build.py): Robot and Mission have examples")
    found = doctest.testmod(module, extraglobs={"rk": rk}, optionflags=doctest.ELLIPSIS)
    assert found.failed == 0, f"{found.failed} example(s) of {module.__name__} failed (see above)"
    assert found.attempted > 10 if module is pyrobotik else found.attempted > 0
