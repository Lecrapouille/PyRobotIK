# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Find desk_external, the scenario of the RobotIK tests that another simulator plays. The examples 06 and 07 use it.

It is in the RobotIK repository, not in its build: ROBOTIK_DIR names the repository, else it is the one of the build
that PyRobotIK uses. The other examples need no such module: PyRobotIK finds the packages of the build by their name.
"""

import os
from pathlib import Path

from pyrobotik import _host


def scenario() -> str:
    """The scenario file. Stops the script with a message when it is not found."""
    build = _host.build_folder()
    root = os.environ.get("ROBOTIK_DIR") or (build.parents[1] if build else "../Robotik")
    file = Path(root) / "tests/Plugin/fixtures/scenarios_only/scenarios/desk_external.scenario.yaml"
    if not file.exists():
        raise SystemExit(f"{file} not found: set ROBOTIK_DIR to the RobotIK repository, or give the file")
    return str(file)
