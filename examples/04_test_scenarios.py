#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Test scenarios with pytest: each seed is one test.

Usage: python3 -m pytest examples/04_test_scenarios.py -v
(needs `pip install -e .` and pytest, and the native part, python3 bindings/build.py, or robotik-run: set
ROBOTIK_BIN).

A scenario of RobotIK is already a test of the robot: it plays a story and checks its assertions (the visitor is
checked in, no collision...). rk.run() plays it to its end and returns the verdict (03_play_scenarios.py). pytest
adds nothing to the robot; it only collects the tests, runs them, and reports which ones failed, beside the other
tests of your project (CI, `pytest -k check_in`, `pytest -x`...).

pytest, for a C++ developer: any function named test_* in a file named test_*.py (or given on the command line) is
a test, like a TEST() of GoogleTest. A plain `assert` is the check: when it fails, pytest prints the values.
"""

import _plugins
import pytest

import pyrobotik as rk

PLUGINS = _plugins.folder()


# One test per seed: @pytest.mark.parametrize calls the function once per value of `seed` (like the
# INSTANTIATE_TEST_SUITE_P of GoogleTest). pytest shows test_check_in[0] ... test_check_in[9]: you see which seed
# fails, and replay it alone with `pytest "examples/04_test_scenarios.py::test_check_in[3]"`.
@pytest.mark.parametrize("seed", range(10))
def test_check_in(seed):
    result = rk.run(PLUGINS / "Reception/scenarios/check_in.scenario.yaml", seed=seed)
    # On a failure, the message lists the assertions of the scenario that did not hold.
    assert result.passed, result.failures


# A scenario without inputs, played with the seed of its file: one run is enough.
def test_reach():
    result = rk.run(PLUGINS / "HelloWorld/scenarios/reach.scenario.yaml")
    assert result.passed, result.failures
