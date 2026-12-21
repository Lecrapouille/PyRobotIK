# 🧭 Watch a robot in 3D

[⏫ Guides](README.md)

Goal: you see your robot, your mission or your learning environment move, in the 3D scene of robotik-sim, from your Python script. Or you take pictures of it on a computer without a screen, for a report or a video of an episode.

RobotIK draws the scene itself, with the library `librobotik-viewer-c`. `python3 bindings/build.py` builds it with the native part. Only this library links OpenGL: a script that draws nothing never loads it.

## 🪟 Open a window

Open the window first, then give it as `view=` to the object. RobotIK attaches the window to the object after the open and before its first step: the robot cameras of a sensed scenario then get their pictures from it. When the object closes, its scene leaves the window by itself, and the next object opened with the window starts again at the first tile.

```python
import pyrobotik as rk

with rk.Window("pick and place", speed=1.0) as window:
    with rk.Mission.load("PickAndPlace/scenarios/pick_and_place.scenario.yaml", view=window) as mission:
        print(mission.run().passed)
```

The mission draws the window by itself after its steps, in `run` and `achieve` too, at most 60 times a second. The left button of the mouse turns the camera, the right button moves it, and the wheel brings it closer. The camera starts where the `host.view` section of the package of the scenario puts it.

`speed=1.0` makes the steps wait for the clock of the wall. Without it, the steps do not wait: this scenario of 8 s then passes in less than a second, and you see only a blink. `speed=0.5` shows it at half speed.

`rk.Robot(model, view=window)` and `rk.rl.VectorEnv(path, count, view=window)` take a view the same way. A `VectorEnv` shows its copy 0, or a grid of copies ([below](#-watch-the-copies-learn)).

Step the object in the thread that opened the window. Close the object before the window: the `with` blocks above do it in the right order. When the user closes the window, it goes from the screen, and the next step raises `SystemExit(0)`: the program ends without a message, as an application does when its window closes, and the `with` blocks close what they opened. A `rk.Plot` does the same when the user closes its figure. To go on without the window, catch `SystemExit`: `window.is_open` is then False, and the steps do not wait any more.

## ✏ Draw the path of the tool

`trail="tool0"` draws the path that the frame `tool0` of each robot follows, as a line of one colour per robot. `mark` draws three small axes (X red, Y green, Z blue) at a point, for example the target of `ik`, until `clear_marks`:

```python
with rk.Window("A 6-axis arm", speed=1.0, trail="tool0") as window:
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=window) as robot:
        robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
        robot.run(2)
        window.mark((0.4, 0, 0.5))                       # where the tool must go
        robot.joints.targets = robot.ik("tool0", position=(0.4, 0, 0.5))
        robot.run(2)
```

![The 6-axis arm with a cyan line from the top of its first pose to the point it reached, where three small axes mark the target.](images/trail.png)

The path keeps its last 2000 points (`trail_points`). The view adds a point when the frame moved by 1 mm or more, so a robot at rest keeps its history. The path starts again when the object is reset. `window.set_trail(None)` removes it, and `set_trail("tool0")` draws it again. The position of a mark is in the world of the simulation; for a robot bolted at the origin it is also the frame of its base, the frame of `ik`. The cameras of the robots never see the path nor the marks.

`examples/01_drive_robot.py --gui` draws the path of the tool and the target of `ik` this way.

## 🧩 Watch the copies learn

A `VectorEnv` of 128 copies is hard to follow through one of them. Give the view a grid: it shows the first copies side by side, one per tile, in reading order (copy 0 at the top left).

```python
with rk.Window("16 candidates", grid=(4, 4), speed=1.0) as window:
    with rk.rl.VectorEnv("HelloWorld/scenarios/hello.scenario.yaml", count=128, view=window) as env:
        observations = env.reset()
        for _ in range(30):
            observations, rewards, terminated, truncated, infos = env.step(policy(observations))
```

The 128 copies still learn in the C++ threads; the window draws the first 16 between two steps. The mouse turns the cameras of every tile together. `rk.Offscreen(grid=(4, 4))` gives the same grid without a screen: `env.picture(960, 720)` is then one picture of the 16 tiles, here 16 candidates that turn the first joint more and more:

![Sixteen copies of the HelloWorld arm in a grid of 4 x 4 tiles; from one tile to the next, the arm turns further.](images/mosaic.png)

`examples/05_rl_random_search.py --gui` shows the 16 first candidates of each generation this way. A grid is for the copies of a `VectorEnv`: `Robot`, `Mission.load`, `rk.run` and `rl.Environment` refuse a view of more than one tile (`ValueError`).

## 📸 Take pictures without a screen

`rk.Offscreen()` makes an OpenGL context without a window. It needs a GPU and EGL (Linux), not a screen: it works over SSH and on a server with a graphics card. Ask the object for pictures:

```python
with rk.Offscreen() as offscreen:
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=offscreen) as robot:
        robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
        robot.run(2)
        picture = robot.picture(640, 480)       # numpy array (480, 640, 3) of uint8, RGB
```

Save it with any image library, for example `PIL.Image.fromarray(picture).save("arm.png")`. A picture waits for the GPU: take one per frame of a video, not one per step of the physics. A window gives pictures too.

## 🏋 Render an environment of Gymnasium

`rk.rl.Environment` takes the `render_mode` of Gymnasium when it is built:

```python
env = rk.rl.Environment("HelloWorld/scenarios/hello.scenario.yaml", render_mode="rgb_array", max_steps=50)
observation, info = env.reset(seed=1)
observation, reward, terminated, truncated, info = env.step(env.action_low * 0)
frame = env.render()                            # numpy array (480, 640, 3); render_size=(w, h) changes it
env.close()
```

`render_mode="human"` opens a window that follows the steps. The wrappers of Gymnasium that record videos (`RecordVideo`) take the `"rgb_array"` mode.

## 👁 The view does not change the run

A view only watches. A script gives the same results with and without its window, and an episode the same rewards. The test `test_a_view_does_not_change_the_run` checks it on PickAndPlace.

The scenario chooses whether the robot cameras see, never the view. A scenario that reads pictures (`perception: { fidelity: sensed }`, as `PickAndPlace/scenarios/pick_and_place_vision.scenario.yaml`) has its cameras drawn with OpenGL, in the context of the window, and `mission.robot.sensors["wrist_camera"].read()` gives them. Without a view, the mission draws them in a context without a screen of its own. A `truth` scenario draws no camera and needs no GPU ([Sensors and Camera](../reference/api.md#-sensors-and-camera), [Simulated and real sensors](https://github.com/Lecrapouille/Robotik/blob/master/doc/concepts/12-simulated-and-real-sensors.md)).

## 📈 Draw it with matplotlib

`rk.Plot` is a simpler view, drawn by matplotlib. It needs no OpenGL: a laptop without a graphics card, a notebook, a machine over SSH. Install matplotlib (`pip install matplotlib`), then give the plot as `view=` where you gave a window. It takes the same arguments:

```python
with rk.Plot("A 6-axis arm", speed=1.0, trail="tool0") as plot:
    with rk.Robot("robotik.robots.generic.arm6.robot_6axis", view=plot) as robot:
        robot.joints.targets = [0, 0.5, 0, 1, 0, 0]
        robot.run(2)
        plot.mark((0.4, 0, 0.5))
```

The plot draws the links of each robot as a line, the boxes and bins as their edges, and each person as a stick with its name. It works for `rk.run` too, and a `grid` gives one 3D axes per copy of a `VectorEnv`. It does not draw the meshes, nor what the cameras of the robots see. The scripts 01, 02, 03 and 05 of `examples/` take `--plot` for this view and `--gui` for the window.

Without a screen, set `MPLBACKEND=Agg`: the plot opens no window, and `picture(width, height)` gives its pictures, without a GPU.

## 🐞 Errors

| Message | What to do |
|---------|------------|
| `the 3D view of RobotIK (librobotik-viewer-c.so) is not found` | Run `python3 bindings/build.py` again: it builds the view library too |
| `Window: ... Cannot open an OpenGL 4.5 window` | There is no screen, or no OpenGL 4.5: use `rk.Offscreen()` |
| `Offscreen: ...` | This computer has no GPU that EGL can use without a screen |
| `no view: open the object with view=...` | `picture()` of an object opened without a view |

## 🚧 Limits

- One view at a time in a script. A grid shows the first copies of a `VectorEnv`, not copies chosen by their index, and its tiles have no text (no number, no return).
- No window in the web page of RobotIK, and `Offscreen` works on Linux only.
- A `Plot` draws at most 25 pictures a second, and a grid of 16 copies is slow: matplotlib draws on the CPU.
