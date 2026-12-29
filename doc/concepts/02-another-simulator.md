# 💡 Another simulator

[⏫ Concepts](README.md)

Think of a play rehearsed in a real theatre. The theatre has its stage, its lights and its clock; the director brings the other actors and the script, and says at the end whether the scene worked. Your simulator is the theatre. RobotIK is the director: it moves the people of the story and judges the assertions, on what your simulator shows it.

## ❓ The problem

A simulator such as Gazebo moves a robot well: physics, sensors, the real robot program. It rarely has people who walk to a desk, answer a question, or leave when nobody greets them. It has no verdict either: someone must look at the run and decide whether the robot did its job. Writing these two parts again for each simulator costs a lot, and the tests of one simulator do not run in another.

## 💡 The idea

The scenario file of RobotIK already holds the people (the **story**) and the verdict (the **assertions**). With `physics: { backend: external }`, RobotIK simulates nothing: it reads, at each step, what your simulator sends, and plays the story and the assertions on it.

| Part | Who does it |
|------|-------------|
| Physics, bodies, sensors, the robot program | your simulator |
| The time | your simulator: it sends its clock at each step |
| The people of the story: where they walk, what they say | RobotIK, which sends them back at each step |
| The assertions and the verdict | RobotIK |
| A value only your simulator knows, as `(skill_succeeded CheckIn)` | your simulator, which sends it in `values` |

The scenario declares the values your simulator sends: `physics.metrics` for numbers it measures, `physics.queries` for questions RobotIK asks it, such as `skill_succeeded`. A value is 0 until your simulator sends it. RobotIK refuses a value the scenario does not declare: a typo is an error, not a silent 0. The [scenario file](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/04-scenario-file.md) page of RobotIK, section "Another simulator", lists the keys.

## ⏱ Who owns the time

Your simulator owns the clock. Each step sends the time since the reset, and that time must grow: RobotIK plays the story up to it. RobotIK never waits for the clock on the wall, so your simulator can run faster or slower than real time, or pause.

This is why `Session.step(time)` takes an absolute time (2.53 s since the reset), not a duration. An absolute time cannot drift: a step lost or sent twice does not shift the story. A planned native binding will advance a simulation that RobotIK owns by a duration (`step(dt)`); the two names stay apart so that nobody mixes them.

```mermaid
sequenceDiagram
    participant S as Simulation
    participant B as your Backend
    participant R as robotik-run --external
    S->>R: start, next run
    S->>B: reset(run)
    B-->>S: Snapshot (poses at start)
    S->>R: reset
    R-->>S: Answer (people at start)
    S->>B: apply(answer)
    loop until answer.finished
        S->>B: advance()
        B-->>S: Snapshot (time, poses, values, said)
        S->>R: step
        R-->>S: Answer (people, said, checks)
        S->>B: apply(answer)
    end
    S->>R: next run, or quit
    R-->>S: JSON report
```

## 💸 What it costs

Nothing is simulated in RobotIK. A range sensor of the world file sees nothing, and a force sensor measures nothing: your simulator must send what the assertions need. The props move only at a reset; during a run, RobotIK knows only where the robots are. Each step is a message over TCP, about a millisecond: 20 steps per second, enough for people who walk, cost about 2 % of a second of computer time per second of simulated time.

## 🔗 See also

- [Connect your simulator](../tutorials/06-your-simulator.md): a backend from start to end.
- [Own the loop of your simulator](../guides/own-the-loop.md): the session, step by step.
- [Another simulator](https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/10-external-simulator.md) in RobotIK: the protocol.
