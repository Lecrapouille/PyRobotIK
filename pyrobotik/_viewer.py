# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""The 3D view of RobotIK: a window (`Window`) or pictures without a screen (`Offscreen`). Private module, public
names. `Plot` (module _plot) is a view drawn by matplotlib, on the same protocol (`_Watch`).

A view is given when a `Robot`, a `Mission` or a learning environment is opened (`view=`): RobotIK attaches it to
the object after the open, before the first step, so that the robot cameras of a sensed scenario get their pictures.
The scene of the object detaches by itself when the object closes. RobotIK draws the scene itself
(librobotik-viewer-c.so, the only part that links OpenGL); Python only says when.
"""

from __future__ import annotations

import time
import weakref
from collections.abc import Sequence
from ctypes import byref, c_double, c_uint8, c_void_p
from typing import TYPE_CHECKING, Any

from . import _native
from ._host import RobotikError

if TYPE_CHECKING:
    from .external import Pose

#: The most pictures per second a window draws by itself: the simulation runs as fast as before, the window shows
#: where it is.
FRAMES_PER_SECOND = 60.0

#: The views whose OpenGL context is open: RobotIK has one context at a time.
_OPEN: weakref.WeakSet[_View] = weakref.WeakSet()

#: The most points a path keeps by default (`trail_points`): about 20 s of a moving tool at 0.01 s a step.
TRAIL_POINTS = 2000

#: What RobotIK says when a scenario reads camera pictures (perception: sensed) and nothing can draw them: the
#: object is then opened again with an OpenGL context of its own (`open_seeing`).
NEEDS_PICTURES = "needs rendered pictures"


class _Watch:
    """What every view gives the objects it shows (`Robot`, `Mission`, `rl.VectorEnv`, `run`): the protocol of
    `view=`. Private: `Window`, `Offscreen` and `Plot` are its views.

    The object opens with `maker_of(view)`, then calls `adopt(view, self)`, `view._follow(now)` after its steps
    (each step when `view._live`), and `view._detach(self)` before it closes. A view of RobotIK needs no call when
    an open fails or the object closes: its scene detaches by itself. `Plot` reads the scenes of its owner, so it
    forgets them in `_detach`.
    """

    #: True: the object calls `_follow` after each step, not after a batch of steps (a view that shows the motion).
    _live = False
    #: The most pictures per second the view draws by itself.
    _frames_per_second = FRAMES_PER_SECOND

    def __init__(self, grid: tuple[int, int], speed: float | None = None):
        if speed is not None and not speed > 0.0:
            raise ValueError("speed must be positive, or None for no wait")
        #: The tiles across and down: (1, 1) shows one object.
        self.grid = grid
        #: How many times as fast as the wall clock the simulation goes; None: as fast as it can.
        self.speed = speed
        self._owner: object | None = None
        self._last_draw = 0.0
        self._start: tuple[float, float] | None = None
        self._last_now = 0.0
        self._interrupted = False

    def _maker(self) -> Any:
        """The maker for an `rk_*_open` call and the struct to keep while the call runs; (None, None): RobotIK opens
        the object without a view of its own."""
        return None, None

    def _adopt(self, owner: object) -> None:
        """`owner` was opened with this view."""
        self._owner = owner

    def _abandon(self) -> None:
        """The object opened with this view failed to open, or a run ended: the view waits for the next object."""
        self._owner = None

    def _detach(self, owner: object) -> None:
        """`owner` is about to be closed: the view draws nothing until the next object is opened with it."""
        if self._owner is owner:
            self._abandon()

    def _follow(self, now: float, scene: Any = None) -> None:
        """Called after the steps of the owner with its clock (s), and by `run` with the scene of the run."""

    def _wait(self, now: float) -> None:
        """With a `speed`, wait until the wall clock catches up with the simulation."""
        if self.speed is None:
            return
        # A clock that went back since the last step (a reset, a new object) starts the count again.
        wall = time.monotonic()
        if self._start is None or now < self._last_now:
            self._start = (now, wall)
        self._last_now = now
        ahead = self._start[1] + (now - self._start[0]) / self.speed - wall
        if ahead > 0.0:
            time.sleep(ahead)

    def _interrupt(self) -> None:
        """The user closed the view: end the program without a message (SystemExit 0), once. Steps after it, when
        the program catches it, go on without the view."""
        if not self._interrupted:
            self._interrupted = True
            raise SystemExit(0)

    def _due(self) -> bool:
        """True when the last picture is older than one frame."""
        return time.monotonic() - self._last_draw >= 1.0 / self._frames_per_second

    def _picture(self, now: float, width: int, height: int) -> Any:
        raise RobotikError(f"{type(self).__name__} gives no picture")

    def close(self) -> None:
        """Close the view. Close the objects it shows first. A `with` block calls it."""

    def __enter__(self) -> Any:
        return self

    def __exit__(self, *_exception: object) -> None:
        self.close()

    def __del__(self) -> None:
        self.close()


class _View(_Watch):
    """What `Window` and `Offscreen` share: the handle, the maker given to RobotIK, and the object drawn."""

    def __init__(self, handle: int | None, what: str, grid: tuple[int, int], trail: str | None, trail_points: int,
                 speed: float | None = None):
        if not handle:
            raise RobotikError(f"{what}: {_native.viewer_error()}")
        super().__init__(grid, speed)
        self._pointer: c_void_p | None = c_void_p(handle)
        _OPEN.add(self)
        if trail is not None or trail_points != TRAIL_POINTS:
            self.set_trail(trail, trail_points)

    def set_trail(self, frame: str | None, points: int = TRAIL_POINTS) -> None:
        """Draw the path that a frame of each robot follows, now and for the objects opened later.

        The path is a line of one colour per robot; the cameras of the robots never see it. It starts again when the
        object is reset. A point is kept when the frame moved by 1 mm or more; the oldest points go first.

        Args:
            frame: A link of the URDF of the robots, such as "tool0"; None: no path. A robot without it draws none.
            points: The most points a path keeps, 2 or more.

        Raises:
            ValueError: Fewer than 2 points.
        """
        if int(points) < 2:
            raise ValueError("a path keeps 2 points or more")
        name = None if not frame else frame.encode()
        _native.viewer_library().rkv_trail(self._handle(), name, int(points))

    def mark(self, pose: Pose | Sequence[float]) -> None:
        """Draw the three axes of a pose (X red, Y green, Z blue) until `clear_marks`: a point you ask a robot to
        reach. The cameras of the robots never see it.

        Args:
            pose: A `Pose`, or a position (x, y, z) in metres, in the world of the simulation (z up). For a robot
                bolted at the origin, the world is its base: give the target of `ik` as it is.

        Raises:
            ValueError: A position that does not have 3 values.
        """
        position = getattr(pose, "position", pose)
        orientation = getattr(pose, "orientation", (1.0, 0.0, 0.0, 0.0))
        values = [float(value) for value in position]
        if len(values) != 3:
            raise ValueError(f"a mark needs a position (x, y, z), not {tuple(position)}")
        values += [float(value) for value in orientation]
        _native.viewer_library().rkv_mark(self._handle(), (c_double * 7)(*values))

    def clear_marks(self) -> None:
        """Remove the axes drawn by `mark`."""
        _native.viewer_library().rkv_clear_marks(self._handle())

    def _handle(self) -> c_void_p:
        if self._pointer is None:
            raise RobotikError("the view is closed")
        return self._pointer

    def _maker(self) -> Any:
        """The maker for an `rk_*_open` call: a pointer to give, and the struct to keep while the call runs. The
        scene it makes also draws the robot cameras when the scenario reads pictures (perception: sensed), in the
        context of this view."""
        # The second argument is ignored by RobotIK: the scenario chooses whether its cameras see.
        maker = _native.viewer_library().rkv_maker(self._handle(), 1)
        return byref(maker), maker

    def _eyes(self) -> Any:
        """The maker of scenes that draw the robot cameras in the context of this view but are not tiles: the
        copies of a pool that the view does not show."""
        maker = _native.viewer_library().rkv_eyes(self._handle())
        return byref(maker), maker

    def _picture(self, now: float, width: int, height: int) -> Any:
        """A picture of the view: a numpy array (height, width, 3) of uint8, or bytes when numpy is missing."""
        if width <= 0 or height <= 0:
            raise ValueError("a picture needs a positive width and height")
        buffer = (c_uint8 * (width * height * 3))()
        status = _native.viewer_library().rkv_picture(self._handle(), float(now), int(width), int(height), buffer)
        if status < 0:
            raise RobotikError(f"picture: {_native.viewer_error()}")
        try:
            import numpy
        except ImportError:
            return bytes(buffer)
        return numpy.frombuffer(buffer, dtype=numpy.uint8).reshape(height, width, 3).copy()

    def close(self) -> None:
        """Close the window or the context. Close the objects it draws first. A `with` block calls it."""
        if getattr(self, "_pointer", None) is not None:
            _native.viewer_library().rkv_close(self._pointer)
            self._pointer = None
            _OPEN.discard(self)


class Window(_View):
    """A window that shows a robot or a scenario in 3D, as robotik-sim does, without its panels.

    Give it as `view=` when you open a `Robot`, a `Mission` or a learning environment. The object then draws the
    window by itself after its steps, at most 60 times a second. With `grid=(4, 4)`, the window shows the first 16
    copies of an `rl.VectorEnv` side by side; the mouse moves the cameras of every tile together. By default the simulation runs as fast as without
    the window, often much faster than real time; give `speed=1.0` to watch it at the pace of the clock. The left
    button of the mouse turns the camera, the right button moves it, the wheel brings it closer. The window only
    watches: the robots see what they see without it, so the run is the same with and without the window.

    Example (it needs a screen, so it is not a doctest)::

        import pyrobotik as rk

        with rk.Window("pick and place", speed=1.0) as window:
            with rk.Mission.load("PickAndPlace/scenarios/pick_and_place.scenario.yaml", view=window) as mission:
                print(mission.run().passed)

    Open the window before the object, and step the object in the thread that opened it. When the user closes
    the window, it goes from the screen and the next step raises SystemExit(0): the program ends, as an
    application does when its window closes, and the `with` blocks close what they opened. To go on without the
    window, catch it: `is_open` is then False and the steps do not wait any more.

    Args:
        title: The title of the window.
        width: The width of the window, in pixels of the screen.
        height: The height of the window.
        speed: None (the default): the steps do not wait. A number: the steps wait so that the simulation goes
            this many times as fast as the clock of the wall (1.0: real time, 0.5: half speed). Only the pace
            changes, not the run.
        grid: The tiles across and down. (1, 1), the default, shows one object; another grid is for the copies of
            an `rl.VectorEnv`.
        trail: A frame of the robots whose path the window draws, such as "tool0" (see `set_trail`); None (the
            default): no path.
        trail_points: The most points a path keeps.

    Raises:
        ValueError: A grid without a tile, or fewer than 2 points of a path.
        RobotikError: No screen, no OpenGL 4.5, or the view part of RobotIK is not built.
    """

    _live = True

    def __init__(self, title: str = "RobotIK", width: int = 1280, height: int = 720, *,
                 speed: float | None = None, grid: tuple[int, int] = (1, 1), trail: str | None = None,
                 trail_points: int = TRAIL_POINTS):
        if speed is not None and not speed > 0.0:
            raise ValueError("speed must be positive, or None for no wait")
        if int(trail_points) < 2:
            raise ValueError("a path keeps 2 points or more")
        columns, rows = _grid(grid)
        handle = _native.viewer_library().rkv_window_open(title.encode(), int(width), int(height), columns, rows)
        super().__init__(handle, "Window", (columns, rows), trail, trail_points, speed)

    @property
    def is_open(self) -> bool:
        """False once the user closed the window (or after `close`)."""
        return self._pointer is not None and bool(_native.viewer_library().rkv_is_open(self._pointer))

    def draw(self, now: float) -> None:
        """Draw the window now, whatever the time since the last picture. It does not wait for the screen.

        Args:
            now: The clock of the object drawn (s): the people of a story play their clips for the time it moved.
        """
        if self.is_open:
            _native.viewer_library().rkv_draw(self._handle(), float(now))
            self._last_draw = time.monotonic()

    def _follow(self, now: float, scene: Any = None) -> None:
        if self.is_open:
            self._wait(now)
            if self._due():
                self.draw(now)
        if self._pointer is not None and not self.is_open:
            self._interrupt()

    def __repr__(self) -> str:
        return f"Window(open={self.is_open})"


class Offscreen(_View):
    """Pictures of a robot or a scenario without a screen: a server, a test, a video of an episode.

    Give it as `view=` when you open a `Robot`, a `Mission` or a learning environment, then ask the object for
    pictures: `picture(width, height)`. RobotIK draws with an OpenGL context without a window (EGL, Linux).

    Example (it needs a GPU, so it is not a doctest; tests/test_viewer.py runs the same)::

        with rk.Offscreen() as offscreen:
            with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=offscreen) as robot:
                robot.run(0.5)
                print(robot.picture(320, 240).shape)        # (240, 320, 3)

    Args:
        grid: As for `Window`: a picture of an `rl.VectorEnv` then holds its first copies side by side.
        trail: As for `Window`.
        trail_points: As for `Window`.

    Raises:
        ValueError: A grid without a tile, or fewer than 2 points of a path.
        RobotikError: No GPU or no EGL on this computer, or the view part of RobotIK is not built.
    """

    def __init__(self, *, grid: tuple[int, int] = (1, 1), trail: str | None = None,
                 trail_points: int = TRAIL_POINTS):
        if int(trail_points) < 2:
            raise ValueError("a path keeps 2 points or more")
        columns, rows = _grid(grid)
        handle = _native.viewer_library().rkv_offscreen_open(columns, rows)
        super().__init__(handle, "Offscreen", (columns, rows), trail, trail_points)

    def __repr__(self) -> str:
        return f"Offscreen(closed={self._pointer is None})"


def _grid(grid: tuple[int, int]) -> tuple[int, int]:
    """The columns and rows of a grid, or ValueError when it has no tile."""
    columns, rows = (int(value) for value in grid)
    if columns <= 0 or rows <= 0:
        raise ValueError(f"grid {tuple(grid)}: at least one column and one row")
    return columns, rows


def maker_of(view: _Watch | None, *, tiles: bool = False) -> Any:
    """The rk_view_maker pointer to give to an rk_*_open call (None for no view), and the struct to keep alive.

    Args:
        tiles: The object opened shows several copies (a VectorEnv); else a grid of more than one tile is refused.
    """
    if view is None:
        return None, None
    if not isinstance(view, _Watch):
        raise TypeError(f"view must be an rk.Window, an rk.Offscreen or an rk.Plot, not {type(view).__name__}")
    if not tiles and view.grid != (1, 1):
        raise ValueError(f"a grid {view.grid} shows the copies of an rl.VectorEnv: give this object a view of one tile")
    return view._maker()


def _own_context() -> Offscreen:
    """A context without a screen for the cameras of a scenario that reads pictures, opened without a view of
    OpenGL."""
    advice = "or write perception.fidelity: truth in the scenario when its cameras are not under test"
    if len(_OPEN) > 0:
        raise RobotikError(f"the scenario reads camera pictures (perception: sensed), and RobotIK has one OpenGL "
                           f"context at a time, held by {next(iter(_OPEN))!r}: give it as view=, close it first, "
                           f"{advice}")
    try:
        return Offscreen()
    except RobotikError as error:
        raise RobotikError(f"the scenario reads camera pictures (perception: sensed), drawn with OpenGL: {error}; "
                           f"{advice}") from error


def _needs_pictures(view: _Watch | None) -> bool:
    """True when the last open failed because a sensed scenario had nothing to draw its cameras with, and an
    OpenGL context of the object can fix it (the view is not one)."""
    return not isinstance(view, _View) and NEEDS_PICTURES in _native.error()


def open_seeing(attempt: Any, view: _Watch | None) -> Any:
    """Open an object (`Mission.load`, `run`) with the maker of `view`: `attempt(maker)` makes the `rk_*_open`
    call. Returns its result and the private `Offscreen` the object closes after itself (None when there is none).

    The scenario chooses whether its cameras see (perception: sensed), never the view. A `Window` or an `Offscreen`
    draws them in its context. Without one (no view, a `Plot`), RobotIK refuses a sensed scenario: it is opened
    again with a context without a screen of its own, as `robotik-sim --headless` does. A `truth` scenario never
    opens a context.
    """
    pointer, kept = maker_of(view)
    result = attempt(pointer)
    if result or not _needs_pictures(view):
        return result, None
    own = _own_context()
    pointer, kept = own._maker()
    result = attempt(pointer)
    del kept
    if not result:
        own.close()
        return result, None
    return result, own


def open_pool_seeing(attempt: Any, view: _Watch | None) -> Any:
    """Open an `rl.VectorEnv`: `attempt(tiles, eyes)` makes the `rk_pool_open` call with the maker of the copies
    shown and the maker of the others (None). Returns its result and the private `Offscreen` the pool closes after
    itself (or None).

    A sensed scenario needs a scene for every copy. A `Window` or an `Offscreen` gives its eyes at once: RobotIK
    uses them only for the copies whose cameras wait for pictures, so a `truth` pool still uses no GPU. Without
    one (no view, a `Plot`), a sensed pool is opened again with the eyes of a context without a screen of its own.
    """
    pointer, kept = maker_of(view, tiles=True)
    if isinstance(view, _View):
        eyes, eyes_kept = view._eyes()
        result = attempt(pointer, eyes)
        del kept, eyes_kept
        return result, None
    result = attempt(pointer, None)
    if result or NEEDS_PICTURES not in _native.error():
        return result, None
    own = _own_context()
    eyes, eyes_kept = own._eyes()
    result = attempt(pointer, eyes)
    del kept, eyes_kept
    if not result:
        own.close()
        own = None
    return result, own


def count_tiles(view: _Watch | None) -> int:
    """How many copies a view shows: 0 without a view."""
    return 0 if view is None else view.grid[0] * view.grid[1]


def abandon(view: _Watch | None) -> None:
    """A run of `rk.run` ended: its scene is freed, and a `Plot` that read it forgets it."""
    if view is not None:
        view._abandon()


def adopt(view: _Watch | None, owner: object) -> None:
    """`owner` was opened with the maker of `view`: it owns the view drawn, and detaches it when it closes."""
    if view is not None:
        view._adopt(owner)


def live(view: _Watch | None) -> bool:
    """True when the object calls `view._follow` after each step: the view shows the motion."""
    return view is not None and view._live


def picture_of(view: _Watch | None, now: float, width: int, height: int) -> Any:
    """The picture of the view of an object, or RobotikError when it was opened without one."""
    if view is None:
        raise RobotikError("no view: open the object with view=rk.Offscreen(), rk.Window(...) or rk.Plot(...)")
    return view._picture(now, width, height)


__all__ = ["FRAMES_PER_SECOND", "Offscreen", "Window"]
