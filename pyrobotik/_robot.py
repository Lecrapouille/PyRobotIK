# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""One robot in this process: its joints, forward and inverse kinematics, MuJoCo physics. Import the names from
`pyrobotik`, not from this module."""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterator, Mapping, Sequence
from ctypes import byref, c_char_p, c_double, c_uint8, c_void_p
from dataclasses import dataclass
from typing import Any

from . import _native, _viewer
from ._host import RobotikError
from .external import Pose

__all__ = ["Camera", "Joint", "JointLimits", "Joints", "Robot", "RobotView", "Sensor", "Sensors"]

#: The kinds of handle the native joint functions take.
ALONE, IN_SCENARIO = 0, 1
#: Joint commands of the native library.
POSITION, VELOCITY, EFFORT, HOLD, RELEASE = range(5)
#: What an inverse kinematics solve places (RobotIK: IkGoal).
WHOLE, POSITION_ONLY, ORIENTATION_ONLY = range(3)
#: Default tolerance of `Joint.reached` (rad or m).
REACHED_TOLERANCE = 0.01
#: Default tolerance of `ik`: how far the solution may put the frame from the target (m, and rad of rotation).
IK_TOLERANCE = 1e-3


@dataclass(frozen=True)
class JointLimits:
    """The limits of a joint, from the model of the robot (URDF).

    Attributes:
        lower: The lowest position (rad, or m for a joint that slides).
        upper: The highest position.
        velocity: The largest speed (rad/s or m/s).
        effort: The largest torque (N.m) or force (N).
    """

    lower: float
    upper: float
    velocity: float
    effort: float


class Joint:
    """One joint of a robot: read where it is, tell where to go.

    Values are in radians for a joint that turns, in metres for a joint that slides (`prismatic`). Setting `target`
    starts a move; the robot moves when the simulation advances (`Robot.run`).

    Example:
        >>> arm = Robot("robotik.robots.generic.arm6.robot_6axis")
        >>> elbow = arm.joints["joint2"]
        >>> elbow.target = 0.5
        >>> arm.run(2.0)
        >>> round(elbow.position, 1), elbow.reached()
        (0.5, True)
    """

    def __init__(self, owner: _Body, index: int, name: str):
        self._owner = owner
        self.index = index
        #: The name of the joint in the model of the robot.
        self.name = name

    @property
    def position(self) -> float:
        """Where the joint is now (rad or m), as the sensors of the robot measure it."""
        return self._owner._state()[0][self.index]

    @property
    def velocity(self) -> float:
        """How fast it moves now (rad/s or m/s)."""
        return self._owner._state()[1][self.index]

    @property
    def effort(self) -> float:
        """The torque (N.m) or force (N) of its motor now."""
        return self._owner._state()[2][self.index]

    @property
    def target(self) -> float:
        """Where the joint goes (rad or m). Set it to move the joint; a value out of the limits is limited."""
        return self._owner._state()[3][self.index]

    @target.setter
    def target(self, value: float) -> None:
        self._owner._command(self.index, POSITION, float(value), self.name)

    @property
    def limits(self) -> JointLimits:
        """Its limits, from the model of the robot."""
        return self._owner._info(self.index)[1]

    @property
    def prismatic(self) -> bool:
        """True for a joint that slides (values in m), False for a joint that turns (rad)."""
        return self._owner._info(self.index)[0]

    def spin(self, velocity: float) -> None:
        """Turn (or slide) at a constant speed (rad/s or m/s) until another command."""
        self._owner._command(self.index, VELOCITY, float(velocity), self.name)

    def push(self, effort: float) -> None:
        """Apply a constant torque (N.m) or force (N) until another command."""
        self._owner._command(self.index, EFFORT, float(effort), self.name)

    def hold(self) -> None:
        """Stay where it is now: the target becomes the measured position."""
        self._owner._command(self.index, HOLD, 0.0, self.name)

    def release(self) -> None:
        """Stop commanding the joint: it moves freely (gravity, contacts)."""
        self._owner._command(self.index, RELEASE, 0.0, self.name)

    def reached(self, tolerance: float = REACHED_TOLERANCE) -> bool:
        """True when the joint is at its target, within `tolerance` (rad or m), and has stopped."""
        status = _native.library().rk_joint_reached(self._owner._handle(), self._owner._kind, self.index, tolerance)
        return bool(_native.check(status, f"joint {self.name}"))

    def __repr__(self) -> str:
        return f"Joint({self.name!r}, position={self.position:.4g}, target={self.target:.4g})"


class Joints(Mapping[str, Joint]):
    """The joints of a robot, by name, in the order of the model.

    A mapping: `joints["joint2"]`, `len(joints)`, `for name in joints`, `joints.names`. The vector properties read
    or command every joint at once, in the order of `names`.

    Example:
        >>> arm = Robot("robotik.robots.generic.arm6.robot_6axis")
        >>> arm.joints.names
        ['joint1', 'joint2', 'joint3', 'joint4', 'joint5', 'joint6']
        >>> arm.joints.targets = [0, 0.5, 0, 1, 0, 0]      # every joint
        >>> arm.joints.targets = {"joint2": 0.3}            # some joints; the others keep their target
        >>> arm.run(2.0)
        >>> [round(q, 1) for q in arm.joints.positions]
        [0.0, 0.3, 0.0, 1.0, 0.0, 0.0]
    """

    def __init__(self, owner: _Body):
        self._owner = owner
        library = _native.library()
        count = _native.check(library.rk_joint_count(owner._handle(), owner._kind), "joints")
        names = [_native.text(library.rk_joint_name(owner._handle(), owner._kind, i)) for i in range(count)]
        self._joints = {name: Joint(owner, i, name) for i, name in enumerate(names)}

    @property
    def names(self) -> list[str]:
        """The names of the joints, in the order of the model."""
        return list(self._joints)

    @property
    def positions(self) -> list[float]:
        """Where every joint is (rad or m)."""
        return self._owner._state()[0]

    @property
    def velocities(self) -> list[float]:
        """How fast every joint moves (rad/s or m/s)."""
        return self._owner._state()[1]

    @property
    def efforts(self) -> list[float]:
        """The torque or force of every motor (N.m or N)."""
        return self._owner._state()[2]

    @property
    def targets(self) -> list[float]:
        """Where every joint goes. Set a list (one value per joint, in the order of `names`) or a dict (some joints
        by name; the others keep their target)."""
        return self._owner._state()[3]

    @targets.setter
    def targets(self, values: Sequence[float] | Mapping[str, float]) -> None:
        if isinstance(values, Mapping):
            for name, value in values.items():
                self[name].target = value
            return
        values = list(values)
        if len(values) != len(self):
            raise ValueError(f"{len(values)} targets for {len(self)} joints ({', '.join(self.names)})")
        for joint, value in zip(self._joints.values(), values):
            if value is not None and not (isinstance(value, float) and math.isnan(value)):
                joint.target = value

    def hold(self) -> None:
        """Every joint stays where it is now."""
        for joint in self._joints.values():
            joint.hold()

    def reached(self, tolerance: float = REACHED_TOLERANCE) -> bool:
        """True when every joint is at its target and has stopped."""
        return all(joint.reached(tolerance) for joint in self._joints.values())

    def __getitem__(self, name: str) -> Joint:
        try:
            return self._joints[name]
        except KeyError:
            raise KeyError(f"no joint {name!r}: the joints are {', '.join(self._joints)}") from None

    def __iter__(self) -> Iterator[str]:
        return iter(self._joints)

    def __len__(self) -> int:
        return len(self._joints)

    def __repr__(self) -> str:
        return f"Joints({self.names})"


class Sensor:
    """A sensor of a robot, as its robot file names it (`robot.sensors["wrist_imu"]`).

    Only a camera gives its measures for now (`Camera.read`); `read` of the other sensors raises.
    """

    def __init__(self, owner: _Body, name: str, kind: str):
        self._owner = owner
        #: The name of the sensor in the robot file.
        self.name = name
        #: What it measures: "camera", "imu", "range", "force_torque", "microphone" or "sensor".
        self.type = kind

    def read(self) -> Any:
        """The last measure of the sensor.

        Raises:
            RobotikError: Reading this type of sensor is not available yet; only a camera gives its measures.
        """
        raise RobotikError(f"sensor {self.name!r}: reading a sensor of type {self.type!r} is not available yet")

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r})"


class Camera(Sensor):
    """A camera of a robot: `read()` gives its last picture.

    A camera has a picture only when its scenario reads pictures (`perception: { fidelity: sensed }`): RobotIK then
    draws it with OpenGL. In a `truth` scenario, no camera is drawn and `read()` gives None.

    Example (it needs a GPU, so it is not a doctest; tests/test_viewer.py runs the same)::

        with rk.Mission.load("PickAndPlace/scenarios/pick_and_place_vision.scenario.yaml") as mission:
            mission.step(0.01, 20)
            print(mission.robot.sensors["wrist_camera"].read().shape)     # (240, 320, 3)
    """

    def read(self) -> Any:
        """The last picture of the camera, rows from the top.

        Returns:
            A numpy array (height, width, 3) of uint8 for colours, (height, width, 1) for gray; bytes in the same
            order when numpy is missing. None when the camera has no picture yet, or when the scenario reads no
            picture (`perception: truth`).
        """
        library = _native.library()
        info = (c_double * 4)()
        name = self.name.encode()
        status = _native.check(library.rk_camera_frame(self._owner._handle(), self._owner._kind, name, info, None, 0),
                               f"camera {self.name!r}")
        if status == 0:
            return None
        width, height, channels = (int(value) for value in info[:3])
        buffer = (c_uint8 * (width * height * channels))()
        status = _native.check(library.rk_camera_frame(self._owner._handle(), self._owner._kind, name, info, buffer,
                                                       len(buffer)), f"camera {self.name!r}")
        if status == 0:
            return None
        try:
            import numpy
        except ImportError:
            return bytes(buffer)
        return numpy.frombuffer(buffer, dtype=numpy.uint8).reshape(height, width, channels).copy()


class Sensors(Mapping[str, Sensor]):
    """The sensors of a robot by name, in the order of its robot file (`robot.sensors`). A robot opened alone from
    its model has none."""

    def __init__(self, owner: _Body):
        text = _native.library().rk_sensors(owner._handle(), owner._kind)
        if text is None:
            raise RobotikError(f"sensors: {_native.error()}")
        self._sensors = {
            entry["name"]: (Camera if entry["type"] == "camera" else Sensor)(owner, entry["name"], entry["type"])
            for entry in json.loads(text)
        }

    def __getitem__(self, name: str) -> Sensor:
        try:
            return self._sensors[name]
        except KeyError:
            raise KeyError(f"no sensor {name!r}; the sensors are {list(self._sensors)}") from None

    def __iter__(self) -> Iterator[str]:
        return iter(self._sensors)

    def __len__(self) -> int:
        return len(self._sensors)

    def __repr__(self) -> str:
        return f"Sensors({list(self._sensors)})"


class _Body:
    """What a robot alone and the robot of a scenario share: joints, sensors and kinematics."""

    _kind = ALONE
    _tool = "tool0"
    _sensors: Sensors | None = None

    @property
    def sensors(self) -> Sensors:
        """The sensors of the robot by name: `robot.sensors["wrist_camera"].read()`."""
        if self._sensors is None:
            self._sensors = Sensors(self)
        return self._sensors

    def _handle(self) -> c_void_p:
        raise NotImplementedError

    def _state(self) -> tuple[list[float], list[float], list[float], list[float]]:
        n = len(self.joints)
        buffer = (c_double * (4 * n))()
        _native.check(_native.library().rk_joint_state(self._handle(), self._kind, buffer), "joints")
        values = list(buffer)
        return values[:n], values[n:2 * n], values[2 * n:3 * n], values[3 * n:]

    def _info(self, index: int) -> tuple[bool, JointLimits]:
        buffer = (c_double * 5)()
        _native.check(_native.library().rk_joint_info(self._handle(), self._kind, index, buffer), f"joint {index}")
        return buffer[0] != 0.0, JointLimits(buffer[1], buffer[2], buffer[3], buffer[4])

    def _command(self, index: int, mode: int, value: float, name: str) -> None:
        status = _native.library().rk_joint_command(self._handle(), self._kind, index, mode, value)
        _native.check(status, f"joint {name}")

    def _posture(self, joints: Sequence[float] | Mapping[str, float]) -> object:
        """An array of one value per joint; NaN keeps the measured value."""
        values = [math.nan] * len(self.joints)
        if isinstance(joints, Mapping):
            for name, value in joints.items():
                values[self.joints[name].index] = float(value)
        else:
            joints = list(joints)
            if len(joints) != len(values):
                raise ValueError(f"{len(joints)} values for {len(values)} joints ({', '.join(self.joints.names)})")
            values = [math.nan if v is None else float(v) for v in joints]
        return _native.doubles(values)

    def fk(self, frame: str | None = None, joints: Sequence[float] | Mapping[str, float] | None = None) -> Pose:
        """Where a frame of the robot is, in the frame of its base (forward kinematics). The robot does not move.

        Args:
            frame: A link or a frame of the model; None takes the tool (`tool0`).
            joints: Compute at these joint values instead of the measured ones: a list (one per joint) or a dict
                (some joints by name).

        Raises:
            RobotikError: The frame or a joint is unknown.
        """
        frame = frame or self._tool
        out = (c_double * 7)()
        posture = None if joints is None else self._posture(joints)
        status = _native.library().rk_frame_pose(self._handle(), self._kind, frame.encode(), posture, 0, out)
        _native.check(status, f"fk({frame!r})")
        return Pose(tuple(out[:3]), tuple(out[3:]))

    def pose(self, frame: str | None = None) -> Pose:
        """Where a frame of the robot is in the world, at the measured joints."""
        frame = frame or self._tool
        out = (c_double * 7)()
        status = _native.library().rk_frame_pose(self._handle(), self._kind, frame.encode(), None, 1, out)
        _native.check(status, f"pose({frame!r})")
        return Pose(tuple(out[:3]), tuple(out[3:]))

    def ik(
        self,
        frame: str | None = None,
        position: Sequence[float] | None = None,
        orientation: Sequence[float] | None = None,
        *,
        seed: Sequence[float] | Mapping[str, float] | None = None,
        tolerance: float = IK_TOLERANCE,
    ) -> list[float] | None:
        """Find the joint values that put a frame at a position (inverse kinematics). The robot does not move: give
        the result to `joints.targets`.

        Args:
            frame: The frame to place; None takes the tool (`tool0`).
            position: (x, y, z) in the frame of the base of the robot (m). None: only the orientation counts.
            orientation: A unit quaternion (w, x, y, z). None: only the position counts.
            seed: Start the search from these joint values instead of the measured ones; the solver goes to the
                solution closest to it (elbow up or down).
            tolerance: How far the solution may put the frame from the target (m for the position, rad for the
                orientation). The solution is checked with `fk`.

        Returns:
            One value per joint, in the order of `joints.names`; None when no solution puts the frame within
            `tolerance` of the target (out of reach, or a pose the joints cannot give).

        Raises:
            ValueError: Neither `position` nor `orientation` is given.
            RobotikError: The frame is unknown.
        """
        if position is None and orientation is None:
            raise ValueError("give a position, an orientation, or both")
        frame = frame or self._tool
        goal = WHOLE if position is not None and orientation is not None else (
            POSITION_ONLY if position is not None else ORIENTATION_ONLY)
        target = _native.doubles([*(position or (0.0, 0.0, 0.0)), *(orientation or (1.0, 0.0, 0.0, 0.0))])
        out = (c_double * len(self.joints))()
        posture = None if seed is None else self._posture(seed)
        status = _native.library().rk_inverse_kinematics(self._handle(), self._kind, frame.encode(), target, goal,
                                                          posture, out)
        if _native.check(status, f"ik({frame!r})") != 1:
            return None
        solution = list(out)
        reached = self.fk(frame, solution)
        if position is not None and math.dist(reached.position, position) > tolerance:
            return None
        if orientation is not None and _angle(reached.orientation, orientation) > tolerance:
            return None
        return solution


def _angle(a: Sequence[float], b: Sequence[float]) -> float:
    """The angle between two orientations given as unit quaternions (rad)."""
    dot = abs(sum(x * y for x, y in zip(a, b))) / (math.hypot(*a) * math.hypot(*b))
    return 2.0 * math.acos(min(1.0, dot))


class Robot(_Body):
    """One robot alone, simulated by MuJoCo in this process: command its joints, compute its kinematics.

    No scenario, no other object: for a first program, a test of a model, a controller written in Python. The
    clock moves only when you call `run` or `step`.

    Example:
        >>> import pyrobotik as rk
        >>> robot = rk.Robot("robotik.robots.generic.arm6.robot_6axis")
        >>> robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
        >>> robot.run(2.0)
        >>> q = robot.ik("tool0", position=(0.4, 0.0, 0.5))      # the joints that put the tool there
        >>> [round(v, 3) for v in robot.fk("tool0", joints=q).position]
        [0.4, 0.0, 0.5]
        >>> robot.joints.targets = q
        >>> robot.run(2.0)
        >>> robot.ik("tool0", position=(5.0, 0.0, 0.0)) is None   # out of reach
        True

    Args:
        model: A model id of a RobotIK pack (`robotik.robots.generic.arm6.robot_6axis`) or the path of a URDF file.
        floor: Add a floor (for a robot that walks or rolls).
        floating_base: The base is free (a robot that walks); False fixes it to the world (an arm).
        view: Shows the robot in 3D: an `rk.Window` (a window, drawn by itself after the steps) or an
            `rk.Offscreen` (pictures without a screen, `picture`). None: no view.

    Raises:
        ValueError: `view` has a grid of more than one tile (a grid is for an `rl.VectorEnv`).
        RobotikError: The model is not found, or its URDF is wrong; the native part is not built.
    """

    def __init__(self, model: str | os.PathLike, *, floor: bool = False, floating_base: bool = False,
                 view: _viewer._Watch | None = None):
        library = _native.library()
        maker, _kept = _viewer.maker_of(view)
        handle = library.rk_robot_open(os.fspath(model).encode(), 1, int(floor), int(floating_base), maker)
        if not handle:
            _viewer.abandon(view)
            raise RobotikError(f"Robot({os.fspath(model)!r}): {_native.error()}")
        self._pointer = c_void_p(handle)
        self._view = view
        _viewer.adopt(view, self)
        #: The model the robot was opened from.
        self.model = os.fspath(model)
        #: The joints of the robot, by name.
        self.joints = Joints(self)
        self._tool = _native.text(library.rk_robot_tool(self._pointer)) or "tool0"

    def _handle(self) -> c_void_p:
        if self._pointer is None:
            raise RobotikError("the robot is closed")
        return self._pointer

    @property
    def time(self) -> float:
        """The clock of the robot (s since it was opened)."""
        return _native.library().rk_robot_time(self._handle())

    @property
    def tool(self) -> str:
        """The frame of the tool: the default frame of `fk` and `ik`."""
        return self._tool

    def step(self, dt: float = 0.01, count: int = 1) -> None:
        """Advance the simulation by `count` steps of `dt` seconds. Write your control loop around it.

        Raises:
            RobotikError: `dt` is not positive; or the backend lost the robot (a motor driver whose link is cut):
                its motors are then in their safe state, the steps after this one are not made, and the message
                says why. MuJoCo never loses the robot.
        """
        if _viewer.live(self._view):
            # One step at a time: the window shows the robot while it moves.
            for _ in range(count):
                self._step(dt, 1)
                self._view._follow(self.time)
        else:
            self._step(dt, count)

    def _step(self, dt: float, count: int) -> None:
        status = _native.check(_native.library().rk_robot_step(self._handle(), dt, count), "step")
        if status == _native.UNHEALTHY:
            why = c_char_p()
            _native.library().rk_robot_health(self._handle(), byref(why))
            raise RobotikError(f"step: the backend lost the robot ({_native.text(why.value) or 'no reason given'})")

    def run(self, duration: float, dt: float = 0.01) -> None:
        """Advance the simulation by `duration` seconds, in steps of `dt`: the joints move toward their targets."""
        self.step(dt, max(1, round(duration / dt)))

    def _scenes(self) -> list[c_void_p]:
        """The scene of the robot (rk_scene), for a view that draws it itself (`Plot`)."""
        return [c_void_p(_native.check_pointer(_native.library().rk_robot_scene(self._handle()), "scene"))]

    def picture(self, width: int = 640, height: int = 480) -> Any:
        """A picture of the robot from the camera of its view (RGB, top row first).

        Returns:
            A numpy array of shape (height, width, 3) of uint8; bytes in the same order when numpy is missing.

        Raises:
            RobotikError: The robot was opened without a view.
        """
        return _viewer.picture_of(self._view, self.time, width, height)

    def close(self) -> None:
        """Free the robot and its physics. A `with` block calls it."""
        if getattr(self, "_pointer", None) is not None:
            if self._view is not None:
                self._view._detach(self)
            _native.library().rk_robot_close(self._pointer)
            self._pointer = None

    def __enter__(self) -> Robot:
        return self

    def __exit__(self, *_exception: object) -> None:
        self.close()

    def __del__(self) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"Robot({self.model!r}, joints={len(self.joints)}, time={self.time:g})"


class RobotView(_Body):
    """The robot of a scenario played in this process (`Mission.robot`): the same joints and kinematics as
    `Robot`; the clock is the one of the mission."""

    _kind = IN_SCENARIO

    def __init__(self, mission: object):
        self._mission = mission
        self.joints = Joints(self)

    def _handle(self) -> c_void_p:
        return self._mission._handle()

    def __repr__(self) -> str:
        return f"RobotView(joints={self.joints.names})"
