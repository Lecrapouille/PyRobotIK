# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Where the tests find RobotIK.

ROBOTIK_BIN names the folder of the RobotIK programs; without it, the tests look in
../Robotik/build/linux-gcc-debug/bin. ROBOTIK_DIR names the RobotIK repository (for its test
fixtures); without it, the folder three levels above ROBOTIK_BIN. The tests that need RobotIK
are skipped when it is not built.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "examples"))


def _bin() -> Path:
    folder = os.environ.get("ROBOTIK_BIN")
    return Path(folder) if folder else ROOT.parent / "Robotik" / "build" / "linux-gcc-debug" / "bin"


@pytest.fixture(scope="session")
def robotik_bin() -> Path:
    """The folder of robotik-run, also put in ROBOTIK_BIN for pyrobotik."""
    folder = _bin().resolve()
    if not (folder / "robotik-run").exists():
        pytest.skip(f"RobotIK is not built: no robotik-run in {folder} (set ROBOTIK_BIN)")
    os.environ["ROBOTIK_BIN"] = str(folder)
    return folder


@pytest.fixture(scope="session")
def plugins(robotik_bin: Path) -> Path:
    """The packages built with RobotIK: HelloWorld, Reception..."""
    return robotik_bin.parent / "lib" / "robotik" / "plugins"


@pytest.fixture(scope="session")
def desk(robotik_bin: Path) -> Path:
    """The package of the RobotIK tests that plays desk_external with another simulator."""
    root = Path(os.environ.get("ROBOTIK_DIR", robotik_bin.parents[2]))
    folder = root / "tests" / "Plugin" / "fixtures" / "scenarios_only"
    if not folder.exists():
        pytest.skip(f"no RobotIK test fixtures in {folder} (set ROBOTIK_DIR)")
    return folder
