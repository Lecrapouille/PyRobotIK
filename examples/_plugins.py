# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Go to the folder of the plugin packages of RobotIK, where paths like HelloWorld/scenarios/... are found.

The folder is <build>/lib/robotik/plugins. <build> is the RobotIK build that bindings/build.py linked with, else the
parent of ROBOTIK_BIN, else ../Robotik/build/linux-gcc-debug.
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def go() -> Path:
    """Change the working folder to the plugin packages of RobotIK and return it."""
    record = ROOT / "pyrobotik" / "_robotik_build.json"
    bin_folder = os.environ.get("ROBOTIK_BIN")
    if record.exists():
        build = Path(json.loads(record.read_text())["build"])
    elif bin_folder:
        build = Path(bin_folder).parent
    else:
        build = ROOT.parent / "Robotik" / "build" / "linux-gcc-debug"
    folder = build / "lib" / "robotik" / "plugins"
    if not folder.is_dir():
        raise SystemExit(f"{folder} not found: build RobotIK, then run python3 bindings/build.py")
    os.chdir(folder)
    return folder
