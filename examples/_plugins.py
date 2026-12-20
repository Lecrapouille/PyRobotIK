# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Find the files of RobotIK that the examples play: its plugin packages, its test package desk_external, robotik-run.

The examples join folder() with the path of a scenario: folder() / "HelloWorld/scenarios/reach.scenario.yaml". The
folder is <build>/lib/robotik/plugins. <build> is the RobotIK build that bindings/build.py linked with, else the parent
of ROBOTIK_BIN, else ../Robotik/build/linux-gcc-debug. desk() is a test package of the RobotIK repository: ROBOTIK_DIR,
else the repository of <build>.

`python3 examples/x.py` and pytest put the folder of the script on sys.path: the examples `import _plugins` as is.
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build() -> Path:
    """The RobotIK build: the one bindings/build.py linked with, else the parent of ROBOTIK_BIN, else the default."""
    record = ROOT / "pyrobotik" / "_robotik_build.json"
    bin_folder = os.environ.get("ROBOTIK_BIN")
    if record.exists():
        return Path(json.loads(record.read_text())["build"])
    if bin_folder:
        return Path(bin_folder).parent
    return ROOT.parent / "Robotik" / "build" / "linux-gcc-debug"


def folder() -> Path:
    """The folder of the plugin packages of RobotIK. Stops the script with a message when it is not found."""
    plugins = build() / "lib" / "robotik" / "plugins"
    if not plugins.is_dir():
        raise SystemExit(f"{plugins} not found: build RobotIK, then run python3 bindings/build.py")
    return plugins


def desk() -> Path:
    """The test package of RobotIK that plays desk_external with another simulator. Stops the script with a message
    when it is not found."""
    root = Path(os.environ.get("ROBOTIK_DIR", build().parents[1]))
    package = root / "tests" / "Plugin" / "fixtures" / "scenarios_only"
    if not package.is_dir():
        raise SystemExit(f"{package} not found: set ROBOTIK_DIR to the RobotIK repository, or give the file")
    return package


def robotik_run() -> Path:
    """robotik-run of the RobotIK build. Stops the script with a message when it is not found."""
    executable = build() / "bin" / "robotik-run"
    if not executable.exists():
        raise SystemExit(f"{executable} not found: build RobotIK, or give the path of robotik-run")
    return executable
