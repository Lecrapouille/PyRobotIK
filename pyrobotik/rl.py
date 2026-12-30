# SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
# Copyright (c) 2020-2026 Quentin Quadrat
#
# This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
# for users who cannot use the GPL, under a commercial license.
# See LICENSING.md for details.

"""Reinforcement learning on RobotIK scenarios: many copies of a scenario, stepped together in C++ threads.

A scenario becomes an environment as follows:

- the **action** is the target of every joint of the robot (rad or m), in the order of `joint_names`;
- the **observation** is the position of every joint, then its speed, then the value of each condition of
  `observe`;
- the **reward** is the sum of the conditions of `reward`, each times its weight, at each step; `success` and
  `failure` are added when the scenario ends and passes or fails;
- an episode **ends** with the scenario (`terminated`: its `stop_when`, its `timeout`, its controller) or after
  `max_steps` (`truncated`).

Choose a scenario whose controller does not command the joints (no behavior tree, no planner): the policy does.

    import pyrobotik as rk

    env = rk.rl.VectorEnv("HelloWorld/scenarios/hello.scenario.yaml", count=128,
                          reward={"(distance robot.tool0 robot.base_link)": -1.0})
    observations = env.reset()
    for _ in range(100):
        actions = policy(observations)                      # shape (128, actions)
        observations, rewards, terminated, truncated, infos = env.step(actions)

`VectorEnv` needs numpy. With gymnasium installed, `action_space` and `observation_space` are Gymnasium spaces;
`Environment` is a `gymnasium.Env` of one copy.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from ctypes import POINTER, c_double, c_float, c_longlong, c_uint8, c_void_p
from pathlib import Path
from typing import Any

from . import _host, _native, _viewer
from ._host import RobotikError

__all__ = ["Environment", "VectorEnv"]

#: RobotIK EpisodeEnd values (Learning/Environment.hpp).
SUCCESS, FAILURE, TIME_LIMIT, ABORTED = 1, 2, 3, 4
ENDS = {0: "", SUCCESS: "success", FAILURE: "failure", TIME_LIMIT: "time limit", ABORTED: "aborted"}


def _numpy() -> Any:
    try:
        import numpy
    except ImportError:
        raise RobotikError("pyrobotik.rl needs numpy: pip install numpy") from None
    return numpy


class VectorEnv:
    """`count` copies of a scenario, stepped together by C++ threads (RobotIK `EnvironmentPool`).

    One call of `step` steps every copy: Python crosses into C++ once, not `count` times. The arrays it returns are
    views on the buffers of RobotIK: copy them to keep them after the next step. A copy whose episode ends starts
    again at once, with the next seed; its observation is then the one of the new episode, and
    `infos[i]["final_observation"]` is the last one of the old episode.

    Example:
        >>> import numpy as np
        >>> env = rk.rl.VectorEnv("HelloWorld/scenarios/hello.scenario.yaml", count=4, max_steps=50)
        >>> env.num_envs, env.action_size, env.observation_size
        (4, 6, 12)
        >>> observations = env.reset()
        >>> observations.shape
        (4, 12)
        >>> actions = np.zeros((4, env.action_size), dtype=np.float32)
        >>> actions[:, 1] = 0.5                               # every copy raises joint2
        >>> for _ in range(20):
        ...     observations, rewards, terminated, truncated, infos = env.step(actions)
        >>> bool(abs(observations[0, 1] - 0.5) < 0.05)
        True

    Args:
        path: A scenario file of a RobotIK package, found as for `rk.run`.
        count: How many copies.
        threads: How many C++ threads step them; 0 takes one per core.
        seed: The master seed: copy i, episode k plays the seed derived from (seed, i, k).
        robot: The id of the robot the policy commands; None takes the only robot of the scenario.
        observe: Conditions of RobotIK whose values are added to the observation: `["(distance robot.tool0 cube)"]`.
        reward: The reward of each step: a condition (weight 1), or conditions with their weights:
            `{"(distance robot.tool0 cube)": -1.0}`. None: no reward at each step.
        success: Added to the reward when the scenario ends and passes.
        failure: Added to the reward when the scenario ends and fails.
        control_period: The time between two actions (s of the scenario).
        physics_step: The step of the physics (s); `control_period / physics_step` physics steps per action.
        max_steps: Actions per episode before it is cut (`truncated`); 0: no cut, the scenario ends it.
        view: Shows copies in 3D: an `rk.Window` (a window, drawn by itself after the steps) or an `rk.Offscreen`
            (pictures, `picture`). A view of one tile shows copy 0; a `grid=(4, 4)` shows the first 16 copies side
            by side. The view only watches: the copies shown learn as the others, and their steps on the C++
            threads use no GPU. None: no view.

    The scenario chooses whether the robot cameras see, never the view. A scenario that reads pictures
    (`perception: { fidelity: sensed }`, as `PickAndPlace/scenarios/pick_and_place_vision.rl.yaml`) has the cameras
    of every copy drawn with OpenGL, in the context of the view or of a context without a screen of its own, and
    `camera(name)` gives them. The C++ threads step the copies; the pictures are drawn after each `step` on this
    thread, so a picture shows the world one action before, and says so. A `truth` scenario
    (`pick_and_place.rl.yaml`) draws no camera, and its steps use no GPU.

    Raises:
        RobotikError: The scenario does not load, a condition does not compile, numpy or the native part is
            missing; the controller of the scenario runs skills that reserve the joints the actions command (give
            a scenario for learning, without such a controller, as `PickAndPlace/scenarios/pick_and_place.rl.yaml`);
            the scenario reads camera pictures and this computer has no GPU, or another `Window` or `Offscreen`
            is open and not given as `view`.
    """

    def __init__(
        self,
        path: str | os.PathLike,
        count: int = 8,
        *,
        threads: int = 0,
        seed: int = 0,
        robot: str | None = None,
        observe: Sequence[str] = (),
        reward: str | Mapping[str, float] | None = None,
        success: float = 0.0,
        failure: float = 0.0,
        control_period: float = 0.05,
        physics_step: float = 0.01,
        max_steps: int = 200,
        view: _viewer._Watch | None = None,
    ):
        np = _numpy()
        library = _native.library()
        rewards = {} if reward is None else ({reward: 1.0} if isinstance(reward, str) else dict(reward))
        weights = (c_double * max(1, len(rewards)))(*rewards.values())
        handle, own = _viewer.open_pool_seeing(
            lambda maker, eyes: library.rk_pool_open(
                _host.scenario_file(path).encode(), _native.plugins_folder(), (robot or "").encode(), int(count),
                int(threads), int(seed), "\n".join(observe).encode(), "\n".join(rewards).encode(), weights,
                float(success), float(failure), float(control_period), float(physics_step), int(max_steps), maker,
                min(_viewer.count_tiles(view), int(count)) if count > 0 else 0, eyes,
            ),
            view)
        if not handle:
            raise RobotikError(f"VectorEnv({os.fspath(path)!r}): {_native.error()}")
        self._pointer: c_void_p | None = c_void_p(handle)
        self._view = view
        self._own = own
        self._control_period = float(control_period)
        #: The time drawn for copy 0: one control period per step. The pool has no clock of its own.
        self._clock = 0.0
        #: The scenario file.
        self.path = os.fspath(path)
        #: The conditions added to the observation, in order.
        self.observe = list(observe)
        sizes = (c_longlong * 3)()
        _native.check(library.rk_pool_sizes(self._pointer, sizes), "VectorEnv")
        #: How many copies of the scenario.
        self.num_envs = int(sizes[0])
        #: The size of one observation.
        self.observation_size = int(sizes[1])
        #: The size of one action: one target per joint.
        self.action_size = int(sizes[2])
        names = _native.text(library.rk_pool_joint_names(self._pointer))
        #: The joints the actions command, in order.
        self.joint_names = [name for name in names.splitlines() if name]
        lower, upper = (c_double * self.action_size)(), (c_double * self.action_size)()
        _native.check(library.rk_pool_joint_limits(self._pointer, lower, upper), "VectorEnv")
        #: The lowest and highest target of each joint (rad or m): the bounds of the actions.
        self.action_low = np.array(lower, dtype=np.float32)
        self.action_high = np.array(upper, dtype=np.float32)

        actions, observations = POINTER(c_float)(), POINTER(c_float)()
        rewards_buffer, dones, ends = POINTER(c_float)(), POINTER(c_uint8)(), POINTER(c_uint8)()
        _native.check(library.rk_pool_buffers(self._pointer, actions, observations, rewards_buffer, dones, ends),
                      "VectorEnv")
        n = self.num_envs
        self._actions = np.ctypeslib.as_array(actions, shape=(n, self.action_size))
        self._observations = np.ctypeslib.as_array(observations, shape=(n, self.observation_size))
        self._rewards = np.ctypeslib.as_array(rewards_buffer, shape=(n,))
        self._ends = np.ctypeslib.as_array(ends, shape=(n,))
        final = _native.check_pointer(library.rk_pool_final_observations(self._pointer), "VectorEnv")
        self._final_observations = np.ctypeslib.as_array(final, shape=(n, self.observation_size))
        # Last: a view that reads the scenes of the copies needs their number.
        _viewer.adopt(view, self)
        _viewer.adopt(own, self)

    def _handle(self) -> c_void_p:
        if self._pointer is None:
            raise RobotikError("the environment is closed")
        return self._pointer

    def _scenes(self) -> list[c_void_p]:
        """The scenes (rk_scene) of the copies a view shows, from copy 0: as many as its grid has tiles."""
        library = _native.library()
        shown = min(_viewer.count_tiles(self._view), self.num_envs)
        return [c_void_p(_native.check_pointer(library.rk_pool_scene(self._handle(), i), "scene"))
                for i in range(shown)]

    @property
    def action_space(self) -> Any:
        """The actions of one copy, as a `gymnasium.spaces.Box` (needs gymnasium)."""
        spaces = _gymnasium().spaces
        return spaces.Box(self.action_low, self.action_high, dtype=_numpy().float32)

    @property
    def observation_space(self) -> Any:
        """The observations of one copy, as a `gymnasium.spaces.Box` (needs gymnasium)."""
        np = _numpy()
        return _gymnasium().spaces.Box(-np.inf, np.inf, shape=(self.observation_size,), dtype=np.float32)

    def reset(self) -> Any:
        """Start every copy at its first episode.

        Returns:
            The observations, an array of shape (num_envs, observation_size).
        """
        _native.check(_native.library().rk_pool_reset(self._handle()), "reset")
        self._clock = 0.0
        return self._observations

    def step(self, actions: Any) -> tuple[Any, Any, Any, Any, list[dict[str, Any]]]:
        """Step every copy with its row of `actions`, for one `control_period`.

        Args:
            actions: An array of shape (num_envs, action_size): the target of every joint of every copy. Each
                target is limited to `action_low`, `action_high`.

        Returns:
            observations (num_envs, observation_size), rewards (num_envs,), terminated (num_envs,) True where the
            scenario ended, truncated (num_envs,) True where `max_steps` cut the episode, and a dict per copy:
            `{"end": "success", "final_observation": array}` where an episode ended, empty elsewhere. The array is
            what the copy saw at the end, before it started again: an algorithm that estimates the value of a state
            needs it where `truncated` is True, because the task was not over.
        """
        np = _numpy()
        self._actions[:] = np.clip(np.asarray(actions, dtype=np.float32).reshape(self._actions.shape),
                                   self.action_low, self.action_high)
        _native.check(_native.library().rk_pool_step(self._handle()), "step")
        self._clock += self._control_period
        if self._view is not None:
            self._view._follow(self._clock)
        ends = self._ends
        terminated = (ends == SUCCESS) | (ends == FAILURE)
        truncated = (ends == TIME_LIMIT) | (ends == ABORTED)
        infos = [{"end": ENDS[int(end)], "final_observation": self._final_observations[i].copy()} if end else {}
                 for i, end in enumerate(ends)]
        return self._observations, self._rewards, terminated, truncated, infos

    def camera(self, name: str) -> Any:
        """What a camera of the robot sees in every copy: the pictures that the robots read.

        The copies draw their cameras after each `step`, on this thread, once their C++ threads stepped them; a
        camera takes the picture at its next sample. A picture so shows the world one action before.

        Args:
            name: The name of the camera in the robot file, such as "wrist_camera".

        Returns:
            A numpy array (num_envs, height, width, 3) of uint8 (channels 1 for a gray camera), rows from the top;
            black for a copy whose camera has no picture yet. None while no copy has one: after `reset` and
            the first `step`, or always for a scenario that reads no picture (`perception: truth`).

        Raises:
            RobotikError: The robot has no sensor of this name, or it is not a camera.
        """
        np = _numpy()
        library = _native.library()
        info = (c_double * 4)()
        key = name.encode()
        pictures: list[Any] = []
        shape = None
        for copy in range(self.num_envs):
            status = _native.check(library.rk_pool_camera_frame(self._handle(), copy, key, info, None, 0),
                                   f"camera {name!r}")
            if status == 0:
                pictures.append(None)
                continue
            width, height, channels = (int(value) for value in info[:3])
            buffer = (c_uint8 * (width * height * channels))()
            _native.check(library.rk_pool_camera_frame(self._handle(), copy, key, info, buffer, len(buffer)),
                          f"camera {name!r}")
            picture = np.frombuffer(buffer, dtype=np.uint8).reshape(height, width, channels)
            shape = shape or picture.shape
            pictures.append(picture)
        if shape is None:
            return None
        out = np.zeros((self.num_envs, *shape), dtype=np.uint8)
        for copy, picture in enumerate(pictures):
            if picture is not None and picture.shape == shape:
                out[copy] = picture
        return out

    def picture(self, width: int = 640, height: int = 480) -> Any:
        """A picture of the copies shown, from the camera of the view (RGB, top row first): copy 0, or the whole
        grid of the view.

        Returns:
            A numpy array of shape (height, width, 3) of uint8.

        Raises:
            RobotikError: The environments were opened without a view.
        """
        return _viewer.picture_of(self._view, self._clock, width, height)

    def close(self) -> None:
        """Free the copies and their threads. A `with` block calls it."""
        if getattr(self, "_pointer", None) is not None:
            if self._view is not None:
                self._view._detach(self)
            if self._own is not None:
                self._own._detach(self)
            _native.library().rk_pool_close(self._pointer)
            self._pointer = None
            if self._own is not None:
                self._own.close()
                self._own = None

    def __enter__(self) -> VectorEnv:
        return self

    def __exit__(self, *_exception: object) -> None:
        self.close()

    def __del__(self) -> None:
        self.close()

    def __len__(self) -> int:
        return self.num_envs

    def __repr__(self) -> str:
        return (f"VectorEnv({self.path!r}, count={self.num_envs}, actions={self.action_size}, "
                f"observations={self.observation_size})")


def _gymnasium() -> Any:
    try:
        import gymnasium
    except ImportError:
        raise RobotikError("the spaces need gymnasium: pip install gymnasium") from None
    return gymnasium


try:
    import gymnasium as _gym

    _Base: Any = _gym.Env
except ImportError:
    _Base = object


class Environment(_Base):  # type: ignore[misc,valid-type]
    """One copy of a scenario, with the API of Gymnasium: `reset() -> (observation, info)`,
    `step(action) -> (observation, reward, terminated, truncated, info)`.

    A `gymnasium.Env` when gymnasium is installed, so that the libraries of reinforcement learning take it
    (Stable-Baselines3: `PPO("MlpPolicy", env)`). For many copies at once, prefer `VectorEnv`.

    Example:
        >>> env = rk.rl.Environment("HelloWorld/scenarios/hello.scenario.yaml", max_steps=50)
        >>> observation, info = env.reset(seed=1)
        >>> observation, reward, terminated, truncated, info = env.step(env.action_low * 0)

    `render_mode="human"` opens a window that follows the episodes; `render_mode="rgb_array"` makes `render()`
    return a picture, taken without a screen. The view only watches: the episodes are the same with and without
    it.

    Args:
        path: A scenario file of a RobotIK package.
        render_mode: None, `"human"` (a window, drawn after each step) or `"rgb_array"` (`render()` returns a
            numpy array of shape (height, width, 3)).
        render_size: The (width, height) of the pictures of `"rgb_array"`.
        **options: As for `VectorEnv` (`observe`, `reward`, `success`, `failure`, `max_steps`...).

    Raises:
        ValueError: An unknown render mode.
    """

    metadata: dict[str, Any] = {"render_modes": ["human", "rgb_array"], "render_fps": 20}

    def __init__(self, path: str | os.PathLike, *, render_mode: str | None = None,
                 render_size: tuple[int, int] = (640, 480), **options: Any):
        if render_mode not in (None, "human", "rgb_array"):
            raise ValueError(f"render_mode must be None, 'human' or 'rgb_array', not {render_mode!r}")
        self._options = dict(options)
        self._path = path
        #: The render mode of Gymnasium, given at construction.
        self.render_mode = render_mode
        self._render_size = render_size
        self._view: _viewer._Watch | None = None
        if render_mode == "human":
            self._view = _viewer.Window(Path(os.fspath(path)).name.split(".")[0])
        elif render_mode == "rgb_array":
            self._view = _viewer.Offscreen()
        # One action per control period: the pace of a window that shows each step.
        self.metadata = {**self.metadata, "render_fps": round(1.0 / options.get("control_period", 0.05))}
        self._vector = VectorEnv(path, 1, threads=1, view=self._view, **options)
        #: The bounds of the actions, as in `VectorEnv`.
        self.action_low = self._vector.action_low
        self.action_high = self._vector.action_high
        if _Base is not object:
            self.action_space = self._vector.action_space
            self.observation_space = self._vector.observation_space

    @property
    def joint_names(self) -> list[str]:
        """The joints the action commands, in order."""
        return self._vector.joint_names

    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None) -> tuple[Any, dict]:
        """Start an episode. A seed starts the sequence of seeds again from it."""
        if seed is not None:
            self._vector.close()
            self._vector = VectorEnv(self._path, 1, threads=1, view=self._view, **{**self._options, "seed": seed})
        return self._vector.reset()[0].copy(), {}

    def step(self, action: Any) -> tuple[Any, float, bool, bool, dict[str, Any]]:
        """Command the joints for one control period."""
        observations, rewards, terminated, truncated, infos = self._vector.step(_numpy().asarray(action)[None, :])
        # The copy already started again: the end of an episode is what it saw before.
        observation = infos[0].get("final_observation", observations[0]).copy()
        return observation, float(rewards[0]), bool(terminated[0]), bool(truncated[0]), infos[0]

    def render(self) -> Any:
        """With `"rgb_array"`: the picture of the scenario now. With `"human"`: draw the window now. None
        otherwise."""
        if self.render_mode == "rgb_array":
            return self._vector.picture(*self._render_size)
        if isinstance(self._view, _viewer.Window):
            self._view.draw(self._vector._clock)
        return None

    def close(self) -> None:
        """Free the scenario, and its window or its context."""
        self._vector.close()
        if self._view is not None:
            self._view.close()
            self._view = None
