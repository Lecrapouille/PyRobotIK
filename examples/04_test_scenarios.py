#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Test scenarios with pytest: each seed is one test.

Usage: python3 -m pytest examples/04_test_scenarios.py
"""

import sys
from pathlib import Path

import pytest

# Let the tests find pyrobotik and _plugins without `pip install`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _plugins  # noqa: E402
import pyrobotik as rk  # noqa: E402


# Before each test, go to the folder of the plugin packages of RobotIK (pytest puts the folder back after).
@pytest.fixture(autouse=True)
def in_plugins(monkeypatch):
    monkeypatch.chdir(_plugins.go())


# One test per seed: pytest shows test_check_in[0] ... test_check_in[9], so you see which seed fails.
# A scenario is a test of the robot; pytest only collects them and reports, like for any other test.
@pytest.mark.parametrize("seed", range(10))
def test_check_in(seed):
    assert rk.run("Reception/scenarios/check_in.scenario.yaml", seed=seed).passed


# A scenario without inputs: one run is enough.
def test_reach():
    assert rk.run("HelloWorld/scenarios/reach.scenario.yaml").passed
