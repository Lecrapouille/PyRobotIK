# 🎓 A mission that plans

[⏫ Tutorials](README.md)

`rk.run` gives the verdict of a scenario once it ended. Sometimes you want to be inside the run: give the robot a goal, follow it, ask the world a question in the middle. In this tutorial, you load a pick-and-place scenario in your Python program, give a goal to its **planner**, and read what happened. You need the setup of [the first tutorial](01-drive-a-robot.md#-install), with the native part built.

## 📄 The scenario and its domain

The PickAndPlace package of RobotIK has a 6-axis arm with a vacuum cup, a red cube on a table, and a box. Its scenario `PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml` gives the robot no fixed sequence of moves: it gives a goal to a planner.

```yaml
  controller:
    planner:
      domain: scenarios/pick_and_place.domain.pddl
      goal:
        - (in red_cube box)
```

A planner chooses the actions that lead to a goal. It reads them in a **domain** file, written in PDDL, a language of planning. The domain of PickAndPlace has three actions: `detect` an object (look at it), `pick` it (needs the cup empty), and `place` it in a bin (needs it held):

```text
  (:action pick
    :parameters (?o - graspable)
    :precondition (and (seen ?o) (hand_empty))
    :effect (and (holding ?o) (not (hand_empty))))
```

The goal `(in red_cube box)` is a **literal**: a fact that must become true. The C++ of the package binds each action to the skills of the robot (move above the cube, go down, turn the vacuum on...). [The PDDL planner](https://github.com/Lecrapouille/Robotik/blob/master/doc/concepts/08-pddl-planner.md) in RobotIK explains how.

## ▶ Load the mission

```python
>>> import pyrobotik as rk
>>> mission = rk.Mission("PickAndPlace/scenarios/pick_and_place_pddl.scenario.yaml")
>>> mission
Mission('pick_and_place_pddl', time=0, status='IDLE')
```

The scenario is now in your program: its world, its robot, the library of its package. Its clock is at 0 and nothing moves yet. Ask the world a question with a condition of RobotIK, the same language as the assertions of a scenario:

```python
>>> mission.evaluate("(distance robot.tool0 red_cube)")
0.6123354361549365
>>> mission.holds("(inside red_cube box)")
False
```

The tool is 61 cm from the cube, and the cube is not in the box. `mission.robot` gives the robot, with the joints, `fk` and `ik` of [the first tutorial](01-drive-a-robot.md).

## 🎯 Give a goal

```python
>>> mission.achieve("(in red_cube box)")
True
>>> mission.status, round(mission.time, 2)
('SUCCESS', 6.17)
>>> mission.holds("(inside red_cube box)")
True
```

`achieve` gave the goal to the planner, then advanced the simulation until the planner reached it: 6.17 seconds of simulated time. The planner found the plan detect, pick, place; the skills moved the arm; the cup took the cube and dropped it in the box. `achieve` returns False if the planner gives up or if the time runs out (`timeout=60` seconds by default).

The goal is any literal of the domain. To stop with the cube in the cup, ask for `(holding red_cube)`. A word that starts with `?` is any object: with `(in ?thing box)`, the planner chooses what goes in the box. A goal that does not fit the domain is refused before anything moves, with the message of RobotIK:

```text
pyrobotik.RobotikError: achieve: submit: (in blue_cube box): 'blue_cube' is neither an entity with a kind nor a constant
```

## ✅ The verdict

The scenario file also has assertions. `run` advances to the end of the scenario and gives the `Result` that `rk.run` gives:

```python
>>> result = mission.run()
>>> result
Result('pick_and_place_pddl', case='default', seed=42, passed=True, outcome='controller succeeded')
>>> for check in result.checks:
...     print(check)
...
[PASS] controller.success  (controller.success = 1)
[PASS] (inside red_cube box)  ((inside red_cube box) = 1)
[PASS] (== (holding gripper) 0)  ((holding gripper) = 0)
[PASS] (== (collision_count robot) 0)  ((collision_count robot) = 0)
[PASS] (== planner.replans 0)  (planner.replans = 0)
[PASS] (< time 30)  (time = 6.17)
[PASS] (= (believed (holding red_cube)) (holding gripper red_cube))  ((believed (holding red_cube)) = 0)
[PASS] (< (belief_error red_cube) 0.01)  ((belief_error red_cube) = 0)
```

The last two assertions compare what the robot believes with the truth of the simulation: the robot sees the cube with a camera and may be wrong about where it is.

The run ended when the planner reached the goal, as a scenario ends when its controller succeeds. To give another goal, start again with `mission.reset()` (or `mission.reset(seed=7)` for another draw of the random values).

## 🧪 Try

Reset the mission, then advance it by hand: `mission.step(0.01, 100)` advances one second. Between the steps, print `mission.evaluate("(distance robot.tool0 red_cube)")` and the joints of `mission.robot` while the planner works. When does the tool reach the cube?

## 🔗 Next

You followed one run from inside. Next: [Reinforcement learning](05-reinforcement-learning.md), to run many copies of a scenario and let a policy learn.
