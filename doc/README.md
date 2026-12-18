# 🎓 PyRobotIK documentation

PyRobotIK plays the robot scenarios of [RobotIK](https://github.com/Lecrapouille/Robotik) from Python and gives back their verdicts. You write a few lines of Python; RobotIK simulates the robot, plays the story and judges the assertions. The pages are sorted by what you need now, as in the RobotIK documentation.

| Folder | Read it when you want to… |
|--------|---------------------------|
| [🎓 Tutorials](tutorials/README.md) | learn, by doing, in order. Start here |
| [🧭 Guides](guides/README.md) | do one task now: test with pytest, play a failed run again, own the loop of your simulator |
| [💡 Concepts](concepts/README.md) | understand why PyRobotIK works as it does |
| [📖 Reference](reference/README.md) | look up a function, a class, an error message or a word |

## 🚀 Quick paths

| You are… | Read |
|----------|------|
| new to RobotIK | [Play your first scenario](tutorials/01-play-a-scenario.md), then [What PyRobotIK does](concepts/01-what-pyrobotik-does.md) |
| a researcher who compares variants of a scenario | [Many runs in one call](tutorials/02-many-runs.md), then [Test scenarios with pytest](guides/test-with-pytest.md) |
| the author of a simulator (Gazebo, a game engine) | [Connect your simulator](tutorials/03-your-simulator.md), then [Another simulator](concepts/02-another-simulator.md) |
| looking for a name | [API](reference/api.md), [Glossary](reference/glossary.md) |

## 🔗 RobotIK

The files that PyRobotIK plays (world, scenario, experiment, story) are described in the RobotIK documentation: [scenario file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/scenario-file.md), [world file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/world-file.md), [experiment file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/experiment-file.md), [story file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/story-file.md). The protocol between `pyrobotik.external` and RobotIK is [Another simulator](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/external-simulator.md): that page is the contract between the two repositories.
