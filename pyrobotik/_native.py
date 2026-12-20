# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Load the C interface of RobotIK (`librobotik-c.so`, built by RobotIK: `make robotik-c`) with ctypes. Private: use
`pyrobotik.Robot`, `pyrobotik.Mission` and `pyrobotik.rl`.

The library is found in the RobotIK build that bindings/build.py recorded (else in the parent of ROBOTIK_BIN), and
loaded at the first use, not at `import pyrobotik`: the parts that play scenarios with robotik-run work without it.
Its functions and their results are those of robotik_c.h in RobotIK.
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
#: Written by bindings/build.py: the build of RobotIK whose C interface PyRobotIK loads.
BUILD_FILE = HERE / "_robotik_build.json"
DATA_VARIABLE = "ROBOTIK_DATA"
#: The version of robotik_c.h this module was written for (RK_API_VERSION).
API_VERSION = 5
#: rk_status of robotik_c.h.
ERROR, OK, UNHEALTHY = -1, 0, 1

_library: ctypes.CDLL | None = None
_viewer: ctypes.CDLL | None = None
_build: Path | None = None


class ViewMaker(ctypes.Structure):
    """rk_view_maker of robotik_c.h: the function of librobotik-viewer-c that makes a view, and its handle."""

    _fields_ = [("make", c_void_p), ("user", c_void_p)]


_MAKER = POINTER(ViewMaker)

#: rk_stepped of robotik_c.h: called by rk_run after each step with the clock and the scene of the scenario.
STEPPED = ctypes.CFUNCTYPE(c_int, c_double, c_void_p, c_void_p)

_DOUBLES = POINTER(c_double)
_SIGNATURES: dict[str, tuple[Any, list[Any]]] = {
    "rk_api_version": (c_int, []),
    "rk_last_error": (c_char_p, []),
    "rk_robot_open": (c_void_p, [c_char_p, c_int, c_int, c_int, _MAKER]),
    "rk_robot_close": (None, [c_void_p]),
    "rk_robot_step": (c_int, [c_void_p, c_double, c_int]),
    "rk_robot_health": (c_int, [c_void_p, POINTER(c_char_p)]),
    "rk_robot_time": (c_double, [c_void_p]),
    "rk_robot_name": (c_char_p, [c_void_p]),
    "rk_robot_tool": (c_char_p, [c_void_p]),
    "rk_joint_count": (c_int, [c_void_p, c_int]),
    "rk_joint_name": (c_char_p, [c_void_p, c_int, c_int]),
    "rk_joint_info": (c_int, [c_void_p, c_int, c_int, _DOUBLES]),
    "rk_joint_state": (c_int, [c_void_p, c_int, _DOUBLES]),
    "rk_joint_command": (c_int, [c_void_p, c_int, c_int, c_int, c_double]),
    "rk_joint_reached": (c_int, [c_void_p, c_int, c_int, c_double]),
    "rk_frame_pose": (c_int, [c_void_p, c_int, c_char_p, _DOUBLES, c_int, _DOUBLES]),
    "rk_inverse_kinematics": (c_int, [c_void_p, c_int, c_char_p, _DOUBLES, c_int, _DOUBLES, _DOUBLES]),
    "rk_simulation_open": (c_void_p, [c_char_p, c_char_p, _MAKER]),
    "rk_simulation_time": (c_double, [c_void_p]),
    "rk_simulation_close": (None, [c_void_p]),
    "rk_simulation_reset": (c_int, [c_void_p, c_longlong]),
    "rk_simulation_step": (c_int, [c_void_p, c_double, c_int]),
    "rk_simulation_conclude": (c_int, [c_void_p]),
    "rk_simulation_state": (c_char_p, [c_void_p]),
    "rk_simulation_evaluate": (c_char_p, [c_void_p, c_char_p]),
    "rk_simulation_achieve": (c_int, [c_void_p, c_char_p]),
    "rk_run": (c_char_p, [c_char_p, c_longlong, c_char_p, c_char_p, c_char_p, c_int, _MAKER, STEPPED, c_void_p]),
    "rk_pool_open": (c_void_p, [c_char_p, c_char_p, c_char_p, c_int, c_int, c_ulonglong, c_char_p, c_char_p,
                                _DOUBLES, c_double, c_double, c_double, c_double, c_int, _MAKER, c_int, _MAKER]),
    "rk_pool_close": (None, [c_void_p]),
    "rk_pool_sizes": (c_int, [c_void_p, POINTER(c_longlong)]),
    "rk_pool_buffers": (c_int, [c_void_p, POINTER(POINTER(ctypes.c_float)), POINTER(POINTER(ctypes.c_float)),
                               POINTER(POINTER(ctypes.c_float)), POINTER(POINTER(c_uint8)),
                               POINTER(POINTER(c_uint8))]),
    "rk_pool_reset": (c_int, [c_void_p]),
    "rk_pool_step": (c_int, [c_void_p]),
    "rk_pool_joint_names": (c_char_p, [c_void_p]),
    "rk_pool_joint_limits": (c_int, [c_void_p, _DOUBLES, _DOUBLES]),
    "rk_robot_scene": (c_void_p, [c_void_p]),
    "rk_simulation_scene": (c_void_p, [c_void_p]),
    "rk_sensors": (c_char_p, [c_void_p, c_int]),
    "rk_camera_frame": (c_int, [c_void_p, c_int, c_char_p, _DOUBLES, POINTER(c_uint8), c_longlong]),
    "rk_pool_camera_frame": (c_int, [c_void_p, c_int, c_char_p, _DOUBLES, POINTER(c_uint8), c_longlong]),
    "rk_pool_scene": (c_void_p, [c_void_p, c_int]),
    "rk_scene_bodies": (c_char_p, [c_void_p]),
    "rk_scene_poses": (c_int, [c_void_p, _DOUBLES, c_int]),
}

#: The functions of robotik_viewer_c.h (librobotik-viewer-c.so).
_VIEWER_SIGNATURES: dict[str, tuple[Any, list[Any]]] = {
    "rkv_last_error": (c_char_p, []),
    "rkv_window_open": (c_void_p, [c_char_p, c_int, c_int, c_int, c_int]),
    "rkv_offscreen_open": (c_void_p, [c_int, c_int]),
    "rkv_close": (None, [c_void_p]),
    "rkv_maker": (ViewMaker, [c_void_p, c_int]),
    "rkv_eyes": (ViewMaker, [c_void_p]),
    "rkv_detach": (None, [c_void_p]),
    "rkv_draw": (c_int, [c_void_p, c_double]),
    "rkv_is_open": (c_int, [c_void_p]),
    "rkv_picture": (c_int, [c_void_p, c_double, c_int, c_int, POINTER(c_uint8)]),
    "rkv_trail": (c_int, [c_void_p, c_char_p, c_int]),
    "rkv_mark": (c_int, [c_void_p, POINTER(c_double)]),
    "rkv_clear_marks": (None, [c_void_p]),
}


def build_folder() -> Path | None:
    """The folder of the RobotIK build: the one bindings/build.py recorded, else the parent of ROBOTIK_BIN."""
    if BUILD_FILE.exists():
        return Path(json.loads(BUILD_FILE.read_text())["build"])
    folder = os.environ.get(BIN_VARIABLE)
    return Path(folder).resolve().parent if folder else None


def library_path() -> Path | None:
    """Where librobotik-c.so is, or None when no RobotIK build is known."""
    build = build_folder()
    return None if build is None else build / "lib" / "librobotik-c.so"


def available() -> bool:
    """Whether the C interface of RobotIK is built: Robot, Mission and rl need it."""
    path = library_path()
    return path is not None and path.exists()


def library() -> ctypes.CDLL:
    """The C interface of RobotIK, loaded once.

    Raises:
        RobotikError: The library is not built, does not load, or has another version of robotik_c.h.
    """
    global _library, _build
    if _library is not None:
        return _library
    path = library_path()
    if path is None or not path.exists():
        raise RobotikError(
            "the C interface of RobotIK (librobotik-c.so) is not found: build RobotIK, then run "
            "`python3 bindings/build.py` in the PyRobotIK folder (Robot, Mission and rl need it; run() and "
            "Experiment do not)"
        )
    _build = build_folder()
    if _build is not None and DATA_VARIABLE not in os.environ:
        # The models (packs) are found next to the program in RobotIK; the program is Python here.
        packs = _build / "share" / "robotik" / "packs"
        if packs.is_dir():
            os.environ[DATA_VARIABLE] = str(packs)
    try:
        loaded = ctypes.CDLL(str(path))
    except OSError as error:
        raise RobotikError(f"{path} does not load ({error}): build RobotIK again (make robotik-c)") from error
    loaded.rk_api_version.restype = c_int
    loaded.rk_api_version.argtypes = []
    version = loaded.rk_api_version()
    if version != API_VERSION:
        raise RobotikError(
            f"{path} has version {version} of the C interface, this PyRobotIK needs version {API_VERSION}: use the "
            "RobotIK and PyRobotIK of the same release"
        )
    for name, (result, arguments) in _SIGNATURES.items():
        function = getattr(loaded, name)
        function.restype = result
        function.argtypes = arguments
    _library = loaded
    return loaded


def viewer_library() -> ctypes.CDLL:
    """The C interface of the 3D view of RobotIK (librobotik-viewer-c.so), loaded once, after librobotik-c.

    Apart from librobotik-c because only it links OpenGL: a program that draws nothing never loads it.

    Raises:
        RobotikError: The library is not built or does not load.
    """
    global _viewer
    if _viewer is not None:
        return _viewer
    library()
    path = None if _build is None else _build / "lib" / "librobotik-viewer-c.so"
    if path is None or not path.exists():
        raise RobotikError(
            "the 3D view of RobotIK (librobotik-viewer-c.so) is not found: run `python3 bindings/build.py` in the "
            "PyRobotIK folder"
        )
    try:
        loaded = ctypes.CDLL(str(path))
    except OSError as error:
        raise RobotikError(f"{path} does not load ({error}): build RobotIK again (make robotik-viewer-c)") from error
    for name, (result, arguments) in _VIEWER_SIGNATURES.items():
        function = getattr(loaded, name)
        function.restype = result
        function.argtypes = arguments
    _viewer = loaded
    return loaded


def viewer_error() -> str:
    """The message of the last failure of the view library."""
    return (viewer_library().rkv_last_error() or b"").decode()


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


def check_pointer(pointer: int | None, what: str) -> int:
    """Raise RobotikError with the message of RobotIK when a native call returned NULL."""
    if not pointer:
        raise RobotikError(f"{what}: {error()}")
    return pointer


def doubles(values: Any) -> ctypes.Array:
    """A C array of doubles from a sequence of numbers."""
    values = list(values)
    return (c_double * len(values))(*values)


def text(value: bytes | None) -> str:
    return "" if value is None else value.decode()
