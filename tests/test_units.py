# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Tests that need no RobotIK: reading reports, the values of an experiment, the errors given before any run."""

import json
from pathlib import Path

import pytest

import pyrobotik as rk
from pyrobotik import _host
from pyrobotik.external import _pose

DATA = Path(__file__).parent / "data"


def test_a_passed_report_is_read():
    report = rk.Report.load(DATA / "reach.report.json")
    assert report.name == "reach" and report.passed and len(report) == 1
    result = report[0]
    assert (result.scenario, result.case, result.seed) == ("reach", "default", 3)
    assert result.passed and result.outcome == "controller succeeded" and result.time == 0.27
    assert result.metrics == {"time": 0.27}
    assert [check.name for check in result.checks] == ["controller.success", "(< reach.error 0.02)"]
    check = result.checks[1]
    assert check.passed and check.ok and check.value == pytest.approx(0.019558, abs=1e-6)
    assert check.expected == "< 0.02" and check.phase == "within"
    assert result.raw["physics"] == "abstract"
    assert result.failures == [] and report.failures == []


def test_a_failed_report_tells_what_failed():
    report = rk.Report.load(DATA / "desk_failed.report.json")
    assert not report.passed and report.failures == [report[0]]
    result = report[0]
    assert [check.name for check in result.failures] == ["she answers"]
    assert result.story == ["2.05 s go: started", "3.45 s go: done"]
    assert "failures=['she answers']" in repr(result)
    assert str(result).splitlines()[1] == "    [FAIL] she answers  ((said visitor hi) = 0, never true)"
    assert repr(report) == "Report('desk_external', runs=1, passed=False, failures=1)"


def test_a_saved_report_is_the_report_of_robotik_run(tmp_path):
    report = rk.Report.load(DATA / "desk_failed.report.json")
    report.save(tmp_path / "again.json")
    assert json.loads((tmp_path / "again.json").read_text()) == json.loads((DATA / "desk_failed.report.json").read_text())
    assert rk.Report.load(tmp_path / "again.json")[0].seed == 7


def test_an_empty_report_did_not_pass():
    assert not rk.Report("nothing").passed


def test_inputs_are_written_as_robotik_reads_them():
    assert _host.arguments(3, {"host": "Durand", "arrival": 600, "ready": True, "late": False}) == [
        "--seed", "3",
        "--input", "host=Durand", "--input", "arrival=600", "--input", "ready=true", "--input", "late=false",
    ]
    assert _host.arguments(None, None) == []


def test_an_experiment_of_a_scenario_tries_every_combination():
    experiment = rk.Experiment("x.scenario.yaml", inputs={"host": ["Martin", "Durand"], "arrival": range(0, 1200, 600),
                                                          "speed": 1.2}, seeds=range(10))
    assert experiment.combinations() == [
        {"host": "Martin", "arrival": 0, "speed": 1.2},
        {"host": "Martin", "arrival": 600, "speed": 1.2},
        {"host": "Durand", "arrival": 0, "speed": 1.2},
        {"host": "Durand", "arrival": 600, "speed": 1.2},
    ]
    assert len(experiment) == 40
    assert len(rk.Experiment("x.scenario.yaml")) == 1


def test_a_text_input_is_one_value_not_a_list_of_letters():
    assert rk.Experiment("x.scenario.yaml", inputs={"host": "Martin"}).combinations() == [{"host": "Martin"}]


def test_an_experiment_plays_at_least_one_run_at_a_time():
    with pytest.raises(ValueError, match="jobs=0"):
        rk.Experiment("x.scenario.yaml", jobs=0)


def test_an_experiment_file_lists_its_own_runs():
    with pytest.raises(ValueError, match="lists its runs"):
        rk.Experiment("x.experiment.yaml", seeds=[1, 2])
    with pytest.raises(TypeError):
        len(rk.Experiment("x.experiment.yaml"))


def test_run_plays_a_scenario_not_an_experiment():
    with pytest.raises(ValueError, match="Experiment"):
        rk.run("x.experiment.yaml")
    with pytest.raises(ValueError, match="factory"):
        rk.Experiment("x.factory.yaml")


def test_a_missing_robotik_run_says_how_to_find_it(monkeypatch, tmp_path):
    # Without the native part, run() needs robotik-run.
    monkeypatch.setattr(rk._native, "available", lambda: False)
    monkeypatch.setenv("ROBOTIK_BIN", str(tmp_path))
    with pytest.raises(rk.RobotikError, match="ROBOTIK_BIN"):
        rk.run("x.scenario.yaml")
    with pytest.raises(rk.RobotikError, match="not found"):
        rk.run("x.scenario.yaml", executable=tmp_path / "robotik-run")


def test_external_errors_are_robotik_errors():
    assert issubclass(rk.ExternalError, rk.RobotikError)


def test_a_pose_is_written_as_the_protocol_reads_it():
    assert _pose(rk.Pose.from_yaw(1.0, 2.0, 0.0, 0.0)) == {"position": [1.0, 2.0, 0.0], "quaternion": [1.0, 0.0, 0.0, 0.0]}


def test_a_backend_must_advance():
    with pytest.raises(NotImplementedError, match="advance"):
        rk.Backend().advance()
    assert rk.Backend().reset(None) == rk.Snapshot()


def test_a_scenario_is_found_in_the_build_from_any_folder(monkeypatch, tmp_path):
    # The current folder first, then the packages built with RobotIK; a file found nowhere is left to RobotIK.
    built = tmp_path / "build/lib/robotik/plugins/Hello/x.scenario.yaml"
    built.parent.mkdir(parents=True)
    built.touch()
    monkeypatch.setattr(_host, "BUILD_FILE", tmp_path / "none.json")
    monkeypatch.setenv("ROBOTIK_BIN", str(tmp_path / "build/bin"))
    monkeypatch.chdir(tmp_path)
    assert _host.scenario_file("Hello/x.scenario.yaml") == str(built)
    assert _host.scenario_file("Hello/y.scenario.yaml") == "Hello/y.scenario.yaml"
    (tmp_path / "Hello").mkdir()
    (tmp_path / "Hello/x.scenario.yaml").touch()
    assert _host.scenario_file("Hello/x.scenario.yaml") == "Hello/x.scenario.yaml"
