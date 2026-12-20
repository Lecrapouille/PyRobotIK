# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""A simple view drawn by matplotlib (`Plot`): the links of the robots as lines, the boxes as edges, the people as
sticks. Private module, public name.

RobotIK opens the object without a view of its own; after the steps, the plot reads the bodies and their poses from
the scene of the object (rk_scene_bodies, rk_scene_poses of robotik_c.h) and moves its lines.
"""

from __future__ import annotations

import io
import json
import math
import time
from collections.abc import Sequence
from ctypes import c_double, c_void_p
from typing import TYPE_CHECKING, Any

from . import _native, _viewer
from ._host import RobotikError

if TYPE_CHECKING:
    from .external import Pose

#: The height of the stick of a person (m).
PERSON_HEIGHT = 1.75
#: The length of the axes of a mark (m).
MARK_LENGTH = 0.08
#: The half size of the smallest box the axes show (m).
MIN_HALF_SIZE = 0.5
#: Backends of matplotlib that draw no window: the plot then only gives pictures.
NO_WINDOW = {"agg", "cairo", "pdf", "pgf", "ps", "svg", "template"}


def _matplotlib() -> Any:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        raise RobotikError("rk.Plot needs matplotlib: pip install matplotlib") from None
    return plt


def _rotate(q: Sequence[float], v: Sequence[float]) -> tuple[float, float, float]:
    """The vector v turned by the unit quaternion q = (w, x, y, z)."""
    w, x, y, z = q
    vx, vy, vz = v
    # t = 2 q_vec x v; v' = v + w t + q_vec x t
    tx, ty, tz = 2 * (y * vz - z * vy), 2 * (z * vx - x * vz), 2 * (x * vy - y * vx)
    return (vx + w * tx + y * tz - z * ty, vy + w * ty + z * tx - x * tz, vz + w * tz + x * ty - y * tx)


def _box_edges(pose: Sequence[float], size: Sequence[float]) -> list[tuple[tuple[float, ...], tuple[float, ...]]]:
    """The 12 edges of a box centred on a pose (x, y, z, qw, qx, qy, qz), of full extents `size`."""
    position, rotation = pose[:3], pose[3:]
    half = [s / 2 for s in size]
    corners = {}
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                d = _rotate(rotation, (i * half[0], j * half[1], k * half[2]))
                corners[i, j, k] = tuple(p + e for p, e in zip(position, d))
    edges = []
    for (i, j, k), corner in corners.items():
        for other in ((-i, j, k), (i, -j, k), (i, j, -k)):
            if other > (i, j, k):
                edges.append((corner, corners[other]))
    return edges


class _Tile:
    """One 3D axes of the plot and the scene it shows."""

    def __init__(self, axes: Any, label: str):
        self.axes = axes
        self.label = label
        self.scene: c_void_p | None = None
        self.bodies: list[dict[str, Any]] = []
        self.poses: list[tuple[float, ...]] = []
        self.buffer = (c_double * 0)()
        self.trails: dict[int, list[tuple[float, float, float]]] = {}
        self.limits: list[list[float]] | None = None
        self.artists: dict[str, Any] = {}

    def watch(self, scene: c_void_p | None) -> None:
        """Show another scene: its bodies are read again, its paths start again."""
        self.scene = scene
        self.bodies, self.poses, self.trails, self.limits = [], [], {}, None

    def read(self) -> None:
        """Read the poses of the bodies (and the bodies again when their number changed)."""
        if self.scene is None:
            return
        library = _native.library()
        count = _native.check(library.rk_scene_poses(self.scene, self.buffer, len(self.buffer) // 7), "scene")
        if count != len(self.bodies) or count * 7 > len(self.buffer):
            self.bodies = json.loads(_native.text(library.rk_scene_bodies(self.scene)) or "[]")
            self.buffer = (c_double * (7 * len(self.bodies)))()
            count = _native.check(library.rk_scene_poses(self.scene, self.buffer, len(self.bodies)), "scene")
        values = list(self.buffer)
        self.poses = [tuple(values[7 * i:7 * i + 7]) for i in range(count)]


def _artists(tile: _Tile) -> dict[str, Any]:
    """The lines of a tile, empty, drawn once and moved at each picture."""
    from matplotlib.ticker import MaxNLocator
    from mpl_toolkits.mplot3d.art3d import Line3DCollection

    axes = tile.axes
    axes.set_xlabel("x (m)")
    axes.set_ylabel("y (m)")
    axes.set_zlabel("z (m)")
    axes.zaxis.set_major_locator(MaxNLocator(4))
    if tile.label:
        axes.set_title(tile.label, fontsize=8)

    def lines(**style: Any) -> Any:
        return axes.add_collection3d(Line3DCollection([], **style), autolim=False)

    return {
        "links": lines(colors="tab:blue", linewidths=3),
        "joints": axes.plot([], [], [], "o", color="tab:blue", markersize=4)[0],
        "boxes": lines(linewidths=1.5),
        "actors": lines(colors="tab:green", linewidths=4),
        "trails": lines(colors="tab:orange", linewidths=1),
        "marks": lines(linewidths=2),
        "names": [],
    }


def _shapes(tile: _Tile) -> dict[str, list[Any]]:
    """The segments and points of the bodies of a tile: links, joints, edges of boxes, sticks of people, names."""
    shapes: dict[str, list[Any]] = {key: [] for key in ("links", "joints", "boxes", "box_colors", "actors", "names")}
    for body, pose in zip(tile.bodies, tile.poses):
        if math.isnan(pose[0]):  # the body went
            continue
        kind, parent = body["kind"], body["parent"]
        if kind == "link":
            shapes["joints"].append(pose[:3])
            if 0 <= parent < len(tile.poses):
                shapes["links"].append((tile.poses[parent][:3], pose[:3]))
        elif kind in ("box", "container"):
            edges = _box_edges(pose, body.get("size", (0.04, 0.04, 0.04)))
            shapes["boxes"] += edges
            shapes["box_colors"] += [tuple(body.get("color", (0.5, 0.5, 0.5)))] * len(edges)
            shapes["names"].append((body["name"], pose[:3]))
        elif kind == "actor":
            top = (pose[0], pose[1], pose[2] + PERSON_HEIGHT)
            shapes["actors"].append((pose[:3], top))
            shapes["names"].append((body["name"], top))
    return shapes


def _mark_axes(marks: list[tuple[float, ...]]) -> tuple[list[Any], list[str]]:
    """The three axes of each mark (X red, Y green, Z blue), and their colours."""
    segments, colors = [], []
    for mark in marks:
        for axis, color in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), ("red", "green", "blue")):
            tip = _rotate(mark[3:], tuple(MARK_LENGTH * a for a in axis))
            segments.append((mark[:3], tuple(p + t for p, t in zip(mark[:3], tip))))
            colors.append(color)
    return segments, colors


class Plot(_viewer._Watch):
    """A simple 3D view drawn by matplotlib: the links of each robot as a line, the boxes and bins as their edges,
    the people as sticks, the path of a tool and the marks.

    Give it as `view=` like a `Window`, to a `Robot`, a `Mission`, an `rl.VectorEnv` or `rk.run`; the arguments are
    the same. It needs no OpenGL, only matplotlib (`pip install matplotlib`): a laptop, a notebook, a remote
    machine. Without a screen (the backend Agg of matplotlib), it draws no window and only gives pictures
    (`picture`). It shows the bodies, not their meshes, nor what the cameras of the robots see.

    Example (it opens a window, so it is not a doctest; tests/test_plot.py runs the same without a screen)::

        import pyrobotik as rk

        with rk.Plot("A 6-axis arm", speed=1.0, trail="tool0") as plot:
            with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=plot) as robot:
                robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
                robot.run(2)

    Args:
        title: The title of the figure.
        width: The width of the figure, in pixels of the screen.
        height: The height of the figure.
        speed: As for `Window`: None, the steps do not wait; 1.0, real time.
        grid: As for `Window`: the copies of an `rl.VectorEnv` side by side, one 3D axes each.
        trail: A link of the robots whose path the plot draws, such as "tool0"; None: no path.
        trail_points: The most points a path keeps.

    Raises:
        ValueError: A grid without a tile, fewer than 2 points of a path, or a speed that is not positive.
        RobotikError: matplotlib is not installed.
    """

    _live = True
    #: matplotlib draws slower than OpenGL: fewer pictures per second leave the time to the simulation.
    _frames_per_second = 25.0

    def __init__(self, title: str = "RobotIK", width: int = 800, height: int = 800, *, speed: float | None = None,
                 grid: tuple[int, int] = (1, 1), trail: str | None = None,
                 trail_points: int = _viewer.TRAIL_POINTS):
        plt = _matplotlib()
        columns, rows = _viewer._grid(grid)
        super().__init__((columns, rows), speed)
        self.set_trail(trail, trail_points)
        self.title = title
        self._plt = plt
        self._window = plt.get_backend().lower() not in NO_WINDOW
        dpi = 100.0
        self._figure = plt.figure(title, figsize=(width / dpi, height / dpi), dpi=dpi)
        self._heading = self._figure.suptitle(title)
        tiles = columns * rows
        self._tiles = [
            _Tile(self._figure.add_subplot(rows, columns, i + 1, projection="3d"),
                  f"copy {i}" if tiles > 1 else "")
            for i in range(tiles)
        ]
        self._marks: list[tuple[float, ...]] = []
        self._now = 0.0
        self._closed = False
        if self._window:
            plt.show(block=False)

    # -- what a user calls -------------------------------------------------------------------------------------

    @property
    def is_open(self) -> bool:
        """False once the user closed the window of the figure (or after `close`)."""
        if self._closed:
            return False
        return not self._window or self._plt.fignum_exists(self._figure.number)

    def set_trail(self, frame: str | None, points: int = _viewer.TRAIL_POINTS) -> None:
        """Draw the path that a link of each robot follows, as `Window.set_trail` does.

        Raises:
            ValueError: Fewer than 2 points.
        """
        if int(points) < 2:
            raise ValueError("a path keeps 2 points or more")
        self._trail = frame or None
        self._trail_points = int(points)
        for tile in getattr(self, "_tiles", []):
            tile.trails = {}

    def mark(self, pose: Pose | Sequence[float]) -> None:
        """Draw the three axes of a pose (X red, Y green, Z blue) until `clear_marks`, as `Window.mark` does.

        Raises:
            ValueError: A position that does not have 3 values.
        """
        position = [float(v) for v in getattr(pose, "position", pose)]
        if len(position) != 3:
            raise ValueError(f"a mark needs a position (x, y, z), not {tuple(position)}")
        orientation = [float(v) for v in getattr(pose, "orientation", (1.0, 0.0, 0.0, 0.0))]
        self._marks.append(tuple(position + orientation))

    def clear_marks(self) -> None:
        """Remove the axes drawn by `mark`."""
        self._marks.clear()

    def draw(self, now: float) -> None:
        """Draw the figure now, whatever the time since the last picture.

        Args:
            now: The clock of the object drawn (s), shown under the title.
        """
        if not self.is_open:
            return
        self._now = float(now)
        self._heading.set_text(f"{self.title}\nt = {self._now:.2f} s")
        for tile in self._tiles:
            self._draw_tile(tile)
        canvas = self._figure.canvas
        canvas.draw()
        if self._window:
            canvas.flush_events()
        self._last_draw = time.monotonic()

    def close(self) -> None:
        """Close the figure. Close the objects it shows first. A `with` block calls it."""
        if not getattr(self, "_closed", True):
            self._closed = True
            self._plt.close(self._figure)

    def __repr__(self) -> str:
        return f"Plot(open={self.is_open})"

    # -- the protocol of view= ---------------------------------------------------------------------------------

    def _adopt(self, owner: object) -> None:
        super()._adopt(owner)
        scenes = owner._scenes()  # type: ignore[attr-defined]
        for i, tile in enumerate(self._tiles):
            tile.watch(scenes[i] if i < len(scenes) else None)
        self._start = None
        self._read()

    def _abandon(self) -> None:
        # The scenes went with their object: keep the last picture, read nothing more.
        super()._abandon()
        for tile in self._tiles:
            tile.scene = None

    def _follow(self, now: float, scene: Any = None) -> None:
        if scene is not None:
            # rk.run gives its scene at each step; a new run starts its clock again.
            tile = self._tiles[0]
            if tile.scene is None or tile.scene.value != scene or now < self._now:
                tile.watch(c_void_p(scene))
        self._now = float(now)
        if not self.is_open:
            if not self._closed:
                self._interrupt()  # the user closed the figure
            return
        self._read()
        self._wait(now)
        if self._due():
            self.draw(now)
        if not self.is_open and not self._closed:
            self._interrupt()

    def _picture(self, now: float, width: int, height: int) -> Any:
        if width <= 0 or height <= 0:
            raise ValueError("a picture needs a positive width and height")
        self.draw(now)
        dpi = self._figure.dpi
        size = self._figure.get_size_inches()
        buffer = io.BytesIO()
        self._figure.set_size_inches(width / dpi, height / dpi, forward=False)
        try:
            self._figure.savefig(buffer, format="rgba", dpi=dpi)
        finally:
            self._figure.set_size_inches(size, forward=False)
        rgba = buffer.getvalue()
        try:
            import numpy
        except ImportError:
            return bytes(b for i, b in enumerate(rgba) if i % 4 != 3)
        return numpy.frombuffer(rgba, dtype=numpy.uint8).reshape(height, width, 4)[:, :, :3].copy()

    # -- drawing -----------------------------------------------------------------------------------------------

    def _read(self) -> None:
        """Read the poses of every tile and extend the paths."""
        for tile in self._tiles:
            tile.read()
            if self._trail is None:
                continue
            for index, body in enumerate(tile.bodies):
                if body["name"] != self._trail or body["kind"] != "link" or index >= len(tile.poses):
                    continue
                point = tile.poses[index][:3]
                path = tile.trails.setdefault(index, [])
                # A point when the frame moved by 1 mm or more, as the window does.
                if not path or sum((a - b) ** 2 for a, b in zip(point, path[-1])) >= 1e-6:
                    path.append(point)
                    del path[:-self._trail_points]

    def _draw_tile(self, tile: _Tile) -> None:
        if not tile.artists:
            tile.artists = _artists(tile)
        art = tile.artists
        shapes = _shapes(tile)
        art["links"].set_segments(shapes["links"])
        joints = shapes["joints"]
        art["joints"].set_data_3d(*([list(c) for c in zip(*joints)] if joints else ([], [], [])))
        art["boxes"].set_segments(shapes["boxes"])
        art["boxes"].set_color(shapes["box_colors"] or ["grey"])
        art["actors"].set_segments(shapes["actors"])
        art["trails"].set_segments([segment for path in tile.trails.values() for segment in zip(path[:-1], path[1:])])
        marks, mark_colors = _mark_axes(self._marks)
        art["marks"].set_segments(marks)
        art["marks"].set_color(mark_colors or ["red"])
        for text in art["names"]:
            text.remove()
        art["names"] = [tile.axes.text(*at, name, fontsize=7) for name, at in shapes["names"]]
        self._frame(tile, [p[:3] for p in tile.poses if not math.isnan(p[0])] + [m[:3] for m in self._marks])

    def _frame(self, tile: _Tile, points: list[tuple[float, ...]]) -> None:
        """Fit the axes to the bodies, with equal scales; the box only grows, so that the view does not shake."""
        if not points:
            return
        low = [min(p[k] for p in points) for k in range(3)]
        high = [max(p[k] for p in points) for k in range(3)]
        low[2], high[2] = min(low[2], 0.0), max(high[2], PERSON_HEIGHT if any(
            b["kind"] == "actor" for b in tile.bodies) else high[2])
        if tile.limits is not None:
            low = [min(a, b) for a, b in zip(low, tile.limits[0])]
            high = [max(a, b) for a, b in zip(high, tile.limits[1])]
            if [low, high] == tile.limits:
                return
        tile.limits = [low, high]
        # The same scale on the three axes: x and y share a square, z goes from the floor to the highest body.
        half = max(MIN_HALF_SIZE, *((hi - lo) / 2 + 0.1 for lo, hi in zip(low[:2], high[:2])))
        bottom, top = low[2] - 0.05, max(high[2] + 0.1, low[2] + MIN_HALF_SIZE)
        axes = tile.axes
        axes.set_xlim((low[0] + high[0]) / 2 - half, (low[0] + high[0]) / 2 + half)
        axes.set_ylim((low[1] + high[1]) / 2 - half, (low[1] + high[1]) / 2 + half)
        axes.set_zlim(bottom, top)
        axes.set_box_aspect((2 * half, 2 * half, top - bottom))


__all__ = ["Plot"]
