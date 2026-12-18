# 📖 Glossary

[⏫ Reference](README.md)

One word, one meaning. The words of RobotIK (skill, behavior tree, belief, resource...) are in the [RobotIK glossary](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/glossary.md); this page gives the words of these pages.

| Word | Meaning |
|------|---------|
| **actor** | A person (or a vehicle) moved by the story, not by physics. In Python: an `Actor` of an `Answer` |
| **answer** | What RobotIK sends back after each reset or step with another simulator: the actors, what they said, the checks. In Python: `Answer` |
| **assertion** | A condition that the scenario file asks RobotIK to judge, as `(< reach.error 0.02)`. Its verdict is a check |
| **backend** | Your simulator, as PyRobotIK drives it: an object with `reset`, `advance` and `apply` (`Backend`). In a scenario file, `physics: { backend: external }` says that another simulator owns the physics |
| **case** | One entry of an experiment: a scenario, maybe with other values. A scenario played alone has the case `default` |
| **check** | The verdict of one assertion in one run: `PENDING`, `PASS`, `FAIL` or `N/A`. In Python: `Check` |
| **constraint** | A condition on the inputs of a scenario (`constraints:`): the combinations that break it do not exist, and RobotIK refuses them |
| **experiment** | A file (`x.experiment.yaml`) that lists runs to play and compare: cases and seeds. In Python, `Experiment` plays an experiment file, or a scenario with values to try |
| **host** | A program of RobotIK that plays a scenario: `robotik-run` (no window) or `robotik-sim` (3D window) |
| **input** | What changes from one run of a scenario to the next, with its allowed values (`inputs:` of the scenario file). A run gives each input one value |
| **metric** | A number that RobotIK measures and writes in the report at the end of a run (`Result.metrics`) |
| **outcome** | Why a run ended: the controller succeeded, the timeout, the stop condition |
| **package** | A folder with a `plugin.yaml` that lists its scenarios and experiments; RobotIK plays only the files of a package |
| **report** | The results of the runs of one call. `robotik-run --report` writes it as JSON; in Python: `Report` |
| **result** | What one run gives: its verdict, its checks, its metrics. In Python: `Result` |
| **run** | One play of a scenario, with one seed and one value for each input. The same three play the same run again |
| **scenario** | A file (`x.scenario.yaml`) that says what happens, when it stops and what is judged; it names its world |
| **seed** | The number that fixes the random draws of a run: the noise, where a cube starts, the branches of the story |
| **session** | A connection between your program and a host started with `--external`, to send each step. In Python: `pyrobotik.external.Session` |
| **snapshot** | What your simulator measures at one moment: its time, the poses, the values, what its robot said. In Python: `Snapshot` |
| **step** | One message of your simulator to RobotIK: the time and what it measures. RobotIK plays the story up to that time |
| **story** | The part of a scenario that moves the actors: where they walk, what they say, when |
| **world** | A file (`x.world.yaml`) that says what exists: the robots, the objects, the actors, their sensors |
