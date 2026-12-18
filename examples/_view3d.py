# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. See LICENSING.md for details.

"""A small 3D view of an arm for the examples "b": the links as a line, the path of the tool, and fixed marks.

RobotIK simulates; this module only draws, with matplotlib. At each frame, the example gives the positions of the
links (from forward kinematics) and this view moves the line.
"""

from collections.abc import Callable, Sequence

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

Point = tuple[float, float, float]

#: The links of the generic 6-axis arm of RobotIK, from its base to its tool.
ARM6_LINKS = ["base_link", "link1", "link2", "link3", "link4", "link5", "link6", "tool0"]


class ArmView:
    """A 3D figure with an arm, the path of its tool, and marks (points to reach, objects)."""

    def __init__(self, title: str, limits: Point = (0.8, 0.8, 1.3)):
        self.figure = plt.figure(figsize=(7, 7))
        self.axes = self.figure.add_subplot(projection="3d")
        x, y, z = limits
        self.axes.set(xlim=(-x, x), ylim=(-y, y), zlim=(0, z), xlabel="x (m)", ylabel="y (m)", zlabel="z (m)")
        self.axes.set_box_aspect((x, y, z * 0.8))
        (self.arm,) = self.axes.plot([], [], [], "o-", color="tab:blue", linewidth=4, markersize=6, label="arm")
        (self.path,) = self.axes.plot([], [], [], color="tab:orange", linewidth=1, label="path of the tool")
        self.heading = title
        self.title = self.axes.set_title(title)
        self.trail: list[Point] = []

    def mark(self, points: Sequence[Point], label: str, color: str = "tab:red", marker: str = "o", size: int = 40):
        """Draw fixed points: the points to reach, an object, a box."""
        self.axes.scatter(*zip(*points), color=color, marker=marker, s=size, label=label)

    def moving_mark(self, label: str, color: str, marker: str = "s", size: int = 80):
        """A point that moves (an object the robot carries): returns a function that puts it at a position."""
        (dot,) = self.axes.plot([], [], [], marker, color=color, markersize=size ** 0.5, label=label)

        def move(point: Point) -> None:
            dot.set_data_3d([point[0]], [point[1]], [point[2]])

        return move

    def draw(self, links: Sequence[Point], time: float, text: str = "") -> None:
        """Move the arm to the positions of its links (base first, tool last) and extend the path of the tool."""
        self.arm.set_data_3d(*zip(*links))
        self.trail.append(links[-1])
        self.path.set_data_3d(*zip(*self.trail))
        self.title.set_text(f"{self.heading}\nt = {time:.2f} s  {text}")

    def play(self, update: Callable[[int], bool], frame: float, save: str | None, max_frames: int) -> None:
        """Call update(frame index) at each frame until it returns False; show a window, or write a GIF to save."""
        self.axes.legend(loc="upper left")

        def frames():
            index = 0
            while index < max_frames and update(index):
                yield index
                index += 1

        animation = FuncAnimation(self.figure, lambda _: (), frames=frames, interval=frame * 1000,
                                  cache_frame_data=False, repeat=False, save_count=max_frames)
        if save:
            animation.save(save, writer="pillow", fps=round(1 / frame))
            print("saved", save)
        else:
            plt.show()
