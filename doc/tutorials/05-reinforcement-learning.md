# 🎓 Reinforcement learning

[⏫ Tutorials](README.md)

In reinforcement learning, a program (the **policy**) learns what to do by trying: it acts, receives a **reward**, and keeps what brings more reward. It needs thousands of tries, so the simulation must run many copies of the world at once. In this tutorial, you turn a scenario into 128 environments stepped together by RobotIK, and a short program learns joint targets for an arm. You need the setup of [the first tutorial](01-drive-a-robot.md#-install), the native part built and numpy.

## 🧩 A scenario as an environment

An **environment** is what the policy acts on. At each step, the policy sends an **action** and receives an **observation** (what it sees) and a reward. A scenario of RobotIK becomes an environment as follows:

| Part | In PyRobotIK |
|------|--------------|
| action | the target of every joint of the robot (rad or m) |
| observation | the position of every joint, then its speed, then the value of each condition of `observe` |
| reward | the conditions of `reward`, each times its weight, summed at each step |
| end of an **episode** (one try) | the end of the scenario (`terminated`), or `max_steps` actions (`truncated`) |

The conditions are those of the assertions of RobotIK: `(distance robot.tool0 red_cube)`, `time`, a metric of the scenario. Choose a scenario whose controller does not command the joints: the policy does. Here, the HelloWorld scenario `hello.scenario.yaml`: a 6-axis arm, and a logic that only counts the steps and ends the scenario after 2 seconds. An episode is then 2 seconds long.

## 🧪 128 copies

```python
>>> import numpy as np
>>> import pyrobotik as rk
>>> env = rk.rl.VectorEnv("HelloWorld/scenarios/hello.scenario.yaml", count=128,
...                       reward={"(distance robot.tool0 robot.base_link)": -1.0}, max_steps=100)
>>> env
VectorEnv('HelloWorld/scenarios/hello.scenario.yaml', count=128, actions=6, observations=12)
>>> env.joint_names
['joint1', 'joint2', 'joint3', 'joint4', 'joint5', 'joint6']
```

The reward is minus the distance between the tool and the base of the robot: the closer, the better. An action has 6 values, one target per joint; an observation has 12, the 6 positions then the 6 speeds. `env.action_low` and `env.action_high` give the limits of the targets.

`reset` starts every copy; `step` takes one row of actions per copy and returns arrays:

```python
>>> observations = env.reset()
>>> observations.shape
(128, 12)
>>> actions = np.zeros((env.num_envs, env.action_size), dtype=np.float32)
>>> actions[:, 1] = 0.5
>>> for _ in range(100):
...     observations, rewards, terminated, truncated, infos = env.step(actions)
...
>>> observations[0, :6].round(2)
array([0.  , 0.5 , 0.43, 0.  , 0.42, 0.  ], dtype=float32)
>>> rewards[:4]
array([-1.130643, -1.130643, -1.130643, -1.130643], dtype=float32)
```

One `step` is one action held for 0.05 s (`control_period`), that is 5 steps of physics. The 100 steps of the 128 copies (12 800 actions, 64 000 steps of physics) take about one second: the copies run in the C++ threads of RobotIK, and Python crosses into C++ once per step, not 128 times. The arrays are views on the memory of RobotIK: copy them (`observations.copy()`) to keep them after the next step.

A copy whose episode ends starts again at once with the next seed. `terminated[i]` tells that the scenario of copy `i` ended; `truncated[i]`, that `max_steps` cut it; `infos[i]["end"]` says how (`"success"`, `"failure"`, `"time limit"`, `"aborted"`). `observations[i]` is then the start of the next episode, and `infos[i]["final_observation"]` the end of the old one: an algorithm needs it to value an episode that was cut.

## 🎲 Learn by random search

[examples/05_rl_random_search.py](../../examples/05_rl_random_search.py) learns targets that fold the arm. Each of the 128 copies tries one candidate: a target for every joint, held for a whole episode. The best candidate of a generation becomes the centre of the next one, with half the spread:

```python
for generation in range(GENERATIONS):
    candidates = best + spread * rng.standard_normal((env.num_envs, env.action_size)).astype(np.float32)
    candidates[0] = best                       # keep the best one in the race
    env.reset()
    returns = np.zeros(env.num_envs)
    for _ in range(STEPS):
        _, rewards, _, _, _ = env.step(candidates)
        returns += rewards
    best = np.clip(candidates[np.argmax(returns)], env.action_low, env.action_high)
    spread *= 0.5
```

```bash
python3 ~/PyRobotik/examples/05_rl_random_search.py
```

```text
generation 0: best return -13.23, mean -29.53
generation 1: best return -11.64, mean -15.19
generation 2: best return -11.59, mean -12.32
generation 3: best return -11.56, mean -11.77
generation 4: best return -11.56, mean -11.67
best targets {'joint1': 1.58, 'joint2': 1.4, 'joint3': 2.23, 'joint4': 0.05, 'joint5': 1.06, 'joint6': 1.14}
```

The **return** is the sum of the rewards of an episode. The mean return of the 128 copies went from −29.5 to −11.7: the candidates folded the arm more and more. 640 episodes took about 4 seconds. Random search is the simplest policy search; a neural network policy trained by PPO follows the same loop, with the observations as its input.

To watch the copies learn, run the example with `--gui`. A window of 4 x 4 tiles shows the first 16 copies of each generation in real time: copy 0, the best candidate so far, at the top left, and 15 new candidates around it. Then one arm plays the targets learnt. The window does not change the results: the copies shown learn as the others ([Watch a robot in 3D](../guides/watch-in-3d.md#-watch-the-copies-learn)).

## 🏋 With Gymnasium

[Gymnasium](https://gymnasium.farama.org) is the common interface of the libraries of reinforcement learning. Install it (`pip install gymnasium`), and `rk.rl.Environment` is a `gymnasium.Env` of one copy, with `action_space` and `observation_space`:

```python
env = rk.rl.Environment("HelloWorld/scenarios/hello.scenario.yaml",
                        reward={"(distance robot.tool0 robot.base_link)": -1.0}, max_steps=100)
observation, info = env.reset(seed=1)
observation, reward, terminated, truncated, info = env.step(env.action_space.sample())
```

A library such as Stable-Baselines3 takes it as is (`PPO("MlpPolicy", env)`). For many copies, `VectorEnv` is faster; an adapter to the vector interface of Stable-Baselines3 is not written yet.

## 🔗 Next

Next: [Connect your simulator](06-your-simulator.md), to play a scenario in your own simulator.
