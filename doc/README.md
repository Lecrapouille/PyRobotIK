# 🎓 PyRobotIK documentation

PyRobotIK gives [RobotIK](https://github.com/Lecrapouille/Robotik) to Python: drive a robot, give it a mission, test it with scenarios, train it with reinforcement learning, connect your own simulator. You write a few lines of Python; RobotIK simulates the robot, plans, plays the story and judges the assertions. The pages are sorted by what you need now, as in the RobotIK documentation.

| Folder | Read it when you want to… |
|--------|---------------------------|
| [🎓 Tutorials](tutorials/README.md) | learn, by doing, in order. Start here |
| [🧭 Guides](guides/README.md) | do one task now: test with pytest, play a failed run again, own the loop of your simulator |
| [💡 Concepts](concepts/README.md) | understand why PyRobotIK works as it does |
| [📖 Reference](reference/README.md) | look up a function, a class, an error message or a word |

## 🚀 Quick paths

| You are… | Read |
|----------|------|
| new to robots, or to RobotIK | [Drive a robot](tutorials/01-drive-a-robot.md), then [What PyRobotIK does](concepts/01-what-pyrobotik-does.md) |
| a student in robotics (kinematics, control) | [Drive a robot](tutorials/01-drive-a-robot.md), then [Robot](reference/api.md#-robot) in the API |
| a researcher in planning or autonomy | [A mission that plans](tutorials/04-a-mission-that-plans.md), then [Mission](reference/api.md#-mission) in the API |
| a researcher in reinforcement learning | [Reinforcement learning](tutorials/05-reinforcement-learning.md), then [rk.rl](reference/api.md#-rkrl) in the API |
| a researcher who compares variants of a scenario | [Many runs in one call](tutorials/03-many-runs.md), then [Test scenarios with pytest](guides/test-with-pytest.md) |
| the author of a simulator (Gazebo, a game engine) | [Connect your simulator](tutorials/06-your-simulator.md), then [Another simulator](concepts/02-another-simulator.md) |
| looking for a name | [API](reference/api.md), [Glossary](reference/glossary.md) |

## 🔗 RobotIK

The files that PyRobotIK plays (world, scenario, experiment, story) are described in the RobotIK documentation: [scenario file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/04-scenario-file.md), [world file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/02-world-file.md), [experiment file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/08-experiment-file.md), [story file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/07-story-file.md). The protocol between `pyrobotik.external` and RobotIK is [Another simulator](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/10-external-simulator.md): that page is the contract between the two repositories.
