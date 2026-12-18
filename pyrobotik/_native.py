# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Load the native part of PyRobotIK (`_robotik_c.so`, built by bindings/build.py) with ctypes. Private: use
`pyrobotik.Robot`, `pyrobotik.Mission` and `pyrobotik.rl`.

The library is loaded at the first use, not at `import pyrobotik`: the parts that play scenarios with robotik-run
work without it.
"""

from __future__ import annotations

import ctypes
import json
import os
from ctypes import POINTER, c_char_p, c_double, c_int, c_longlong, c_uint8, c_ulonglong, c_void_p
from pathlib import Path
from typing import Any

from ._host import BIN_VARIABLE, RobotikError

HERE = Path(__file__).resolve().parent
LIBRARY = HERE / "_robotik_c.so"
#: Written by bindings/build.py: the build of RobotIK the library was linked with.
BUILD_FILE = HERE / "_robotik_c.json"
DATA_VARIABLE = "ROBOTIK_DATA"

_library: ctypes.CDLL | None = None
_build: Path | None = None

_DOUBLES = POINTER(c_double)
_SIGNATURES: dict[str, tuple[Any, list[Any]]] = {
    "rk_last_error": (c_char_p, []),
    "rk_robot_open": (c_void_p, [c_char_p, c_int, c_int, c_int]),
    "rk_robot_close": (None, [c_void_p]),
    "rk_robot_step": (c_int, [c_void_p, c_double, c_int]),
    "rk_robot_time": (c_double, [c_void_p]),
    "rk_robot_name": (c_char_p, [c_void_p]),
    "rk_robot_tool": (c_char_p, [c_void_p]),
    "rk_joint_count": (c_int, [c_void_p, c_int]),
    "rk_joint_name": (c_char_p, [c_void_p, c_int, c_int]),
    "rk_joint_info": (None, [c_void_p, c_int, c_int, _DOUBLES]),
    "rk_joint_state": (None, [c_void_p, c_int, _DOUBLES]),
    "rk_joint_command": (c_int, [c_void_p, c_int, c_int, c_int, c_double]),
    "rk_joint_reached": (c_int, [c_void_p, c_int, c_int, c_double]),
    "rk_frame_pose": (c_int, [c_void_p, c_int, c_char_p, _DOUBLES, c_int, _DOUBLES]),
    "rk_inverse_kinematics": (c_int, [c_void_p, c_int, c_char_p, _DOUBLES, c_int, _DOUBLES, _DOUBLES]),
    "rk_simulation_open": (c_void_p, [c_char_p, c_char_p]),
    "rk_simulation_close": (None, [c_void_p]),
    "rk_simulation_reset": (c_int, [c_void_p, c_longlong]),
    "rk_simulation_step": (c_int, [c_void_p, c_double, c_int]),
    "rk_simulation_conclude": (c_int, [c_void_p]),
    "rk_simulation_state": (c_char_p, [c_void_p]),
    "rk_simulation_evaluate": (c_char_p, [c_void_p, c_char_p]),
    "rk_simulation_achieve": (c_int, [c_void_p, c_char_p]),
    "rk_pool_open": (c_void_p, [c_char_p, c_char_p, c_char_p, c_int, c_int, c_ulonglong, c_char_p, c_char_p,
                                _DOUBLES, c_double, c_double, c_double, c_double, c_int]),
    "rk_pool_close": (None, [c_void_p]),
    "rk_pool_sizes": (None, [c_void_p, POINTER(c_longlong)]),
    "rk_pool_buffers": (None, [c_void_p, POINTER(POINTER(ctypes.c_float)), POINTER(POINTER(ctypes.c_float)),
                               POINTER(POINTER(ctypes.c_float)), POINTER(POINTER(c_uint8)),
                               POINTER(POINTER(c_uint8))]),
    "rk_pool_reset": (c_int, [c_void_p]),
    "rk_pool_step": (c_int, [c_void_p]),
    "rk_pool_joint_names": (c_char_p, [c_void_p]),
    "rk_pool_joint_limits": (None, [c_void_p, _DOUBLES, _DOUBLES]),
}


def build_folder() -> Path | None:
    """The folder of the RobotIK build: the one the library was linked with, else the parent of ROBOTIK_BIN."""
    if BUILD_FILE.exists():
        return Path(json.loads(BUILD_FILE.read_text())["build"])
    folder = os.environ.get(BIN_VARIABLE)
    return Path(folder).resolve().parent if folder else None


def library() -> ctypes.CDLL:
    """The native library, loaded once.

    Raises:
        RobotikError: The library is not built, or the libraries of RobotIK it needs are not found.
    """
    global _library, _build
    if _library is not None:
        return _library
    if not LIBRARY.exists():
        raise RobotikError(
            "the native part of PyRobotIK is not built: build RobotIK, then run `python3 bindings/build.py` in the "
            "PyRobotIK folder (Robot, Mission and rl need it; run() and Experiment do not)"
        )
    _build = build_folder()
    _check_fresh(_build)
    if _build is not None and DATA_VARIABLE not in os.environ:
        # The models (packs) are found next to the program in RobotIK; the program is Python here.
        packs = _build / "share" / "robotik" / "packs"
        if packs.is_dir():
            os.environ[DATA_VARIABLE] = str(packs)
    try:
        loaded = ctypes.CDLL(str(LIBRARY))
    except OSError as error:
        raise RobotikError(f"{LIBRARY.name} does not load ({error}): build it again with bindings/build.py") from error
    for name, (result, arguments) in _SIGNATURES.items():
        function = getattr(loaded, name)
        function.restype = result
        function.argtypes = arguments
    _library = loaded
    return loaded


def _check_fresh(build: Path | None) -> None:
    """Refuse a library older than the libraries of RobotIK: the C++ classes may have changed since, and the first
    call would crash Python instead of raising an error."""
    if build is None:
        return
    built = LIBRARY.stat().st_mtime
    for name in ("rt", "core", "simulation"):
        linked = build / "lib" / f"librobotik-{name}.so"
        if linked.exists() and linked.resolve().stat().st_mtime > built:
            raise RobotikError(
                f"RobotIK was built again after the native part of PyRobotIK ({linked.name} is newer than "
                f"{LIBRARY.name}): run `python3 bindings/build.py` in the PyRobotIK folder"
            )


def plugins_folder() -> bytes:
    """The folder of the plugin packages of the build, where RobotIK finds the library of a scenario."""
    library()
    if _build is None:
        return b""
    folder = _build / "lib" / "robotik" / "plugins"
    return str(folder).encode() if folder.is_dir() else b""


def error() -> str:
    """The message of the last failure of the native library."""
    return (library().rk_last_error() or b"").decode()


def check(status: int, what: str) -> int:
    """Raise RobotikError with the message of RobotIK when a native call failed (a negative status)."""
    if status < 0:
        raise RobotikError(f"{what}: {error()}")
    return status


def doubles(values: Any) -> ctypes.Array:
    """A C array of doubles from a sequence of numbers."""
    values = list(values)
    return (c_double * len(values))(*values)


def text(value: bytes | None) -> str:
    return "" if value is None else value.decode()
