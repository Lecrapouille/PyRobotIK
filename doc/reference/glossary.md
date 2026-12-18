# 📖 Glossary

[⏫ Reference](README.md)

One word, one meaning. The words of RobotIK (skill, behavior tree, belief, resource...) are in the [RobotIK glossary](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/glossary.md); this page gives the words of these pages.

| Word | Meaning |
|------|---------|
| **action** | What a policy sends at each step of reinforcement learning. In `rk.rl`: the target of every joint of the robot |
| **actor** | A person (or a vehicle) moved by the story, not by physics. In Python: an `Actor` of an `Answer` |
| **answer** | What RobotIK sends back after each reset or step with another simulator: the actors, what they said, the checks. In Python: `Answer` |
| **assertion** | A condition that the scenario file asks RobotIK to judge, as `(< reach.error 0.02)`. Its verdict is a check |
| **backend** | Your simulator, as PyRobotIK drives it: an object with `reset`, `advance` and `apply` (`Backend`). In a scenario file, `physics: { backend: external }` says that another simulator owns the physics |
| **case** | One entry of an experiment: a scenario, maybe with other values. A scenario played alone has the case `default` |
| **check** | The verdict of one assertion in one run: `PENDING`, `PASS`, `FAIL` or `N/A`. In Python: `Check` |
| **constraint** | A condition on the inputs of a scenario (`constraints:`): the combinations that break it do not exist, and RobotIK refuses them |
| **domain** | A PDDL file (`x.domain.pddl`) that lists the actions a planner may choose, with what each one needs and what it changes |
| **environment** | In reinforcement learning, what the policy acts on: here a copy of a scenario. `rk.rl.VectorEnv` steps many copies at once |
| **episode** | One try of a policy in an environment, from a reset to its end: the scenario ends (`terminated`) or `max_steps` cuts it (`truncated`) |
| **experiment** | A file (`x.experiment.yaml`) that lists runs to play and compare: cases and seeds. In Python, `Experiment` plays an experiment file, or a scenario with values to try |
| **forward kinematics** | Where a frame of the robot is, computed from the joint values. In Python: `robot.fk(frame)` |
| **frame** | A point of the robot with its own axes, named in the URDF file: `base_link`, `tool0` |
| **goal** | What a planner must make true: one or more literals, as `(in red_cube box)`. In Python: `mission.achieve(goal)` |
| **host** | A program of RobotIK that plays a scenario: `robotik-run` (no window) or `robotik-sim` (3D window) |
| **input** | What changes from one run of a scenario to the next, with its allowed values (`inputs:` of the scenario file). A run gives each input one value |
| **inverse kinematics** | The joint values that put a frame at a given position (and orientation), computed by RobotIK. In Python: `robot.ik(frame, position=...)` |
| **joint** | Where two parts of a robot turn (an angle in rad) or slide (a length in m) against each other, moved by a motor. In Python: `Joint` |
| **literal** | A fact of PDDL, written in parentheses: `(holding red_cube)`. A goal is made of literals |
| **metric** | A number that RobotIK measures and writes in the report at the end of a run (`Result.metrics`) |
| **native part** | The C++ library of PyRobotIK (`_robotik_c.so`, built by `bindings/build.py`) that runs RobotIK in your Python process: `Robot`, `Mission`, `rl` |
| **observation** | What a policy sees at each step: in `rk.rl`, the positions and speeds of the joints, then the values of the conditions of `observe` |
| **outcome** | Why a run ended: the controller succeeded, the timeout, the stop condition |
| **package** | A folder with a `plugin.yaml` that lists its scenarios and experiments; RobotIK plays only the files of a package |
| **planner** | The part of RobotIK that chooses actions to reach a goal, from a PDDL domain. A scenario uses it with `controller: { planner: ... }` |
| **policy** | The program that chooses the actions in reinforcement learning, from the observations: a neural network, or a table of values |
| **pose** | A position (x, y, z in m) and an orientation (a quaternion w, x, y, z). In Python: `Pose` |
| **report** | The results of the runs of one call. `robotik-run --report` writes it as JSON; in Python: `Report` |
| **result** | What one run gives: its verdict, its checks, its metrics. In Python: `Result` |
| **return** | The sum of the rewards of one episode. A policy learns to make it as high as it can |
| **reward** | The number that tells a policy how well it did at one step. In `rk.rl`: conditions of RobotIK times their weights |
| **run** | One play of a scenario, with one seed and one value for each input. The same three play the same run again |
| **scenario** | A file (`x.scenario.yaml`) that says what happens, when it stops and what is judged; it names its world |
| **seed** | The number that fixes the random draws of a run: the noise, where a cube starts, the branches of the story |
| **session** | A connection between your program and a host started with `--external`, to send each step. In Python: `pyrobotik.external.Session` |
| **snapshot** | What your simulator measures at one moment: its time, the poses, the values, what its robot said. In Python: `Snapshot` |
| **step** | One message of your simulator to RobotIK: the time and what it measures. RobotIK plays the story up to that time |
| **story** | The part of a scenario that moves the actors: where they walk, what they say, when |
| **target** | Where the motor of a joint takes it. In Python: `joint.target`, `robot.joints.targets` |
| **tool frame** | The frame at the end of an arm, where a tool is mounted (`tool0`). In Python: `robot.tool` |
| **URDF** | The XML file that describes a robot: its links, its joints, its limits, its shapes |
| **world** | A file (`x.world.yaml`) that says what exists: the robots, the objects, the actors, their sensors |
