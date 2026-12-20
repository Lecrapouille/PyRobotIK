# AGENTS.md — context for coding agents

PyRobotIK: the Python door to RobotIK (C++ robotics library, `../Robotik`,
https://github.com/Lecrapouille/Robotik). Python >= 3.10, no runtime
dependency (numpy for `rl`). Two parts: a native part (librobotik-c.so, the C API
of RobotIK `src/capi/robotik_c.h`, loaded with ctypes) runs RobotIK in the process: `Robot` (joints, fk, ik),
`Mission` (a scenario stepped from Python, PDDL goals), `rl.VectorEnv`, `run()`
(`rk_run`, the loop of robotik-run), the 3D view (librobotik-viewer-c). A
process part drives the RobotIK hosts (`robotik-run`, `robotik-sim`): play
experiment files (and `run()` without the native part or with `executable=`), read their reports, connect another simulator
(external backend, JSON-RPC over TCP). Sensors, Cell, skills in Python are
future work: ROADMAP.md (a proposal, not the current API).

Read only what the task needs. Load a skill instead of reading the docs:

| Task | Skill (`.claude/skills/`) | Long doc |
|------|---------------------------|----------|
| Change or add public Python API, tests, plan a ROADMAP level | `pyrobotik-api` | ROADMAP.md, doc/reference/api.md |
| Edit docs, README, docstrings | `pyrobotik-docs` | doc/README.md |
| Write world / scenario / experiment YAML of RobotIK | `robotik-scenario` | RobotIK doc/reference/scenario-file.md |
| The protocol with `robotik-run --external` | `pyrobotik-api` | RobotIK doc/reference/external-simulator.md |
| A word you do not know | — | doc/reference/glossary.md |

## Layout

```text
pyrobotik/__init__.py   public facade: everything a user imports
pyrobotik/_host.py      find and call robotik-run (private)
pyrobotik/_report.py    Check, Result, Report: the JSON report (private module, public classes)
pyrobotik/_running.py   run() (in the process with rk_run, else robotik-run), Experiment (private module, public names)
pyrobotik/_simulation.py Simulation, Backend, Snapshot (private module, public names)
pyrobotik/external.py   Session and the protocol types (public module)
pyrobotik/_native.py    load librobotik-c.so (and librobotik-viewer-c.so) of the RobotIK build with ctypes (private)
pyrobotik/_robot.py     Robot, Joints, Joint, RobotView, Sensors, Sensor, Camera (private module, public names)
pyrobotik/_mission.py   Mission (private module, public names)
pyrobotik/rl.py         VectorEnv, Environment (public module, needs numpy)
pyrobotik/_viewer.py    Window, Offscreen: the 3D view given as view= (private module, public names)
pyrobotik/_plot.py      Plot: the view drawn by matplotlib from rk_scene_* (private module, public name)
bindings/build.py       make robotik-c robotik-viewer-c in RobotIK, record its build (pyrobotik/_robotik_build.json)
tests/                  pytest; integration tests need a RobotIK build
examples/               runnable scripts, one per use
doc/                    Diátaxis: tutorials, guides, concepts, reference
tools/check_links.py    relative links of the Markdown files
```

## Commands

```bash
pip install -e .
python3 bindings/build.py              # build librobotik-c in RobotIK and record the build
python3 -m pytest                      # ROBOTIK_BIN=<RobotIK build>/bin, else ../Robotik/build/linux-gcc-debug/bin
python3 tools/check_links.py
```

## Rules

- Users import from `pyrobotik` (and `pyrobotik.external`), never from `_`
  modules.
- Removing or renaming something public: its own commit, marked breaking
  (skill `pyrobotik-api`, "Breaking changes").
- Never document what does not exist; ROADMAP.md holds the future.
- Every file starts with the SPDX header of the other files.
