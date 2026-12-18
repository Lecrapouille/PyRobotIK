#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""Build the native part of PyRobotIK (pyrobotik/_robotik_c.so) against a built RobotIK.

The include folders and the defines are those RobotIK compiled itself with: they are read from its
compile_commands.json (written by its `make`). The library is linked to the shared libraries of RobotIK, found
again at run time through an rpath.

Usage: python3 bindings/build.py [--robotik <RobotIK folder>] [--build <build folder>]
       defaults: ROBOTIK_DIR or ../Robotik; <RobotIK>/build/linux-gcc-debug
"""

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bindings" / "robotik_c.cpp"
TARGET = ROOT / "pyrobotik" / "_robotik_c.so"
#: A file of RobotIK that includes the façades: its flags compile ours.
WITNESS = "src/host/Headless.cpp"
LIBRARIES = ["robotik-simulation", "robotik-core", "robotik-rt"]


def flags(robotik: Path) -> list[str]:
    """The -std, -D, -I and -isystem flags of RobotIK, with absolute paths."""
    database = robotik / "compile_commands.json"
    if not database.exists():
        sys.exit(f"{database} not found: build RobotIK first (make in its folder)")
    for entry in json.loads(database.read_text()):
        if entry["file"].endswith(WITNESS):
            arguments = entry.get("arguments") or shlex.split(entry["command"])
            folder = Path(entry["directory"])
            break
    else:
        sys.exit(f"{WITNESS} is not in {database}")
    out: list[str] = []
    i = 0
    while i < len(arguments):
        argument = arguments[i]
        if argument in ("-isystem", "-I") and i + 1 < len(arguments):
            out += [argument, str(folder / arguments[i + 1])]
            i += 2
            continue
        if argument.startswith("-I"):
            out.append("-I" + str(folder / argument[2:]))
        elif argument.startswith(("-D", "-std=")):
            out.append(argument)
        i += 1
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--robotik", type=Path, default=Path(os.environ.get("ROBOTIK_DIR", ROOT.parent / "Robotik")))
    parser.add_argument("--build", type=Path, default=None)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "g++"))
    options = parser.parse_args()
    robotik = options.robotik.resolve()
    build = (options.build or robotik / "build" / "linux-gcc-debug").resolve()
    libraries = build / "lib"
    command = [
        options.compiler, "-shared", "-fPIC", "-O2", "-g", "-fvisibility=hidden", "-w",
        *flags(robotik),
        str(SOURCE), "-o", str(TARGET),
        f"-L{libraries}", *(f"-l{name}" for name in LIBRARIES),
        f"-Wl,-rpath,{libraries}", "-Wl,--no-undefined", "-pthread",
    ]
    print("building", TARGET.relative_to(ROOT), "against", build)
    subprocess.run(command, check=True)
    (ROOT / "pyrobotik" / "_robotik_c.json").write_text(json.dumps({"build": str(build)}, indent=2) + "\n")
    print("ok")


if __name__ == "__main__":
    main()
