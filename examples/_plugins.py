# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Find the folder of the plugin packages of RobotIK (HelloWorld, Reception, PickAndPlace...).

The examples join it with the path of a scenario: folder() / "HelloWorld/scenarios/reach.scenario.yaml". The folder
is <build>/lib/robotik/plugins. <build> is the RobotIK build that bindings/build.py linked with, else the parent of
ROBOTIK_BIN, else ../Robotik/build/linux-gcc-debug.

`python3 examples/x.py` and pytest put the folder of the script on sys.path: the examples `import _plugins` as is.
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def folder() -> Path:
    """The folder of the plugin packages of RobotIK. Stops the script with a message when it is not found."""
    record = ROOT / "pyrobotik" / "_robotik_build.json"
    bin_folder = os.environ.get("ROBOTIK_BIN")
    if record.exists():
        build = Path(json.loads(record.read_text())["build"])
    elif bin_folder:
        build = Path(bin_folder).parent
    else:
        build = ROOT.parent / "Robotik" / "build" / "linux-gcc-debug"
    plugins = build / "lib" / "robotik" / "plugins"
    if not plugins.is_dir():
        raise SystemExit(f"{plugins} not found: build RobotIK, then run python3 bindings/build.py")
    return plugins
