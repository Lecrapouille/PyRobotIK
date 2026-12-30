#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Build the C interfaces of RobotIK (librobotik-c.so, librobotik-viewer-c.so) and record the build PyRobotIK uses.

The C interfaces live in RobotIK (bindings/c/robotik_c.h, robotik_viewer_c.h for the 3D view): this script runs
`make robotik-c robotik-viewer-c` in the RobotIK folder, then writes pyrobotik/_robotik_build.json. PyRobotIK finds there the library, the programs, the plugin packages and
the data of RobotIK, without ROBOTIK_BIN.

Usage: python3 bindings/build.py [--robotik <RobotIK folder>] [--build <build folder>] [--no-make]
       defaults: ROBOTIK_DIR or ../Robotik; <RobotIK>/build/linux-gcc-debug
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "pyrobotik" / "_robotik_build.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--robotik", type=Path, default=Path(os.environ.get("ROBOTIK_DIR", ROOT.parent / "Robotik")))
    parser.add_argument("--build", type=Path, default=None)
    parser.add_argument("--no-make", action="store_true", help="only record a build where librobotik-c.so exists")
    options = parser.parse_args()
    robotik = options.robotik.resolve()
    build = (options.build or robotik / "build" / "linux-gcc-debug").resolve()
    if not options.no_make:
        print("make robotik-c robotik-viewer-c in", robotik)
        subprocess.run(["make", "-C", str(robotik), "robotik-c", "robotik-viewer-c"], check=True)
    library = build / "lib" / "librobotik-c.so"
    if not library.exists():
        sys.exit(f"{library} not found: build RobotIK (make robotik-c in its folder), or give --build")
    RECORD.write_text(json.dumps({"build": str(build)}, indent=2) + "\n")
    print("PyRobotIK uses", library)


if __name__ == "__main__":
    main()
