---
name: pyrobotik-docs
description: Edit or extend the PyRobotIK documentation in doc/ (tutorials, guides, concepts, reference; README map), the root README.md and the docstrings of pyrobotik/. Use when documenting a new function or class, an API change, an example, or when asked to fix, rewrite or review docs or docstrings.
---

# PyRobotIK documentation

## Check the required information

Before making changes, check that the request and the available project sources
provide all information needed for the task. Read the relevant files first.
If required information is still missing or ambiguous, ask the user precise
questions and wait for their answers before making changes that depend on them.
Do not replace missing information with assumptions. Work that does not depend
on those answers can continue.

PyRobotIK is the door to RobotIK for students and researchers. Audience:
people who know some Python, not robotics, not C++, often French. They
want to play a scenario, test a robot program, or connect their simulator,
in a few lines. The goal: pages that read as if an experienced developer
explained what they understood, not as if a tool described a repository.
Few good pages beat many thin ones. Same rules as RobotIK
(`../Robotik/.claude/skills/robotik-docs/SKILL.md`), adapted to Python.

## Map (Diátaxis)

Each folder has a `README.md` that lists its pages in reading order; a page
starts with its `# 🎓 Title`, then a back link `[⏫ Folder](README.md)`.

One emoji starts every heading (`# 🎓 Tutorials`, `## 🚧 Limits`); none in
the body text. Reuse the usual ones: 🔗 next or see also, 🧪 try, ▶ run,
🚧 limits, 📁 source, 🐞 errors, ✅ checks and assertions. GitHub drops the
emoji from the anchor and keeps the space as a dash (`## 🚧 Limits` →
`#-limits`). Never an emoji with U+FE0F (⚠️ 🖥️ 🛠️ ▶️, keycap digits): the
selector stays in the anchor and links break.

| Folder | Kind | A page… |
|--------|------|---------|
| doc/README.md | map | the four folders, reading order, quick paths by goal |
| doc/tutorials/ | tutorial | teaches by doing, in order (`NN-name.md`), every step runs, ends with `Next:` |
| doc/guides/ | guide | one task now: goal → steps → code → result |
| doc/concepts/ | concept | why: the problem, the idea, the choice and its cost; numbered (`NN-name.md`) |
| doc/reference/ | reference | tables of facts, no story: API, errors, glossary |

A page does one job. When a text mixes kinds, split it: steps in a tutorial
or a guide, the why in a concept, the facts in the reference; link them.
Names: lower case with dashes. Inserting a numbered page: renumber the
pages after it and fix the links (`python3 tools/check_links.py`).

Put a fact in one place and link to it. The root README.md has a
documentation table and the shortest example of each level: keep it in
sync. The YAML files (world, scenario, experiment, story) and the protocol
are documented in RobotIK: link its pages on GitHub
(`https://github.com/Lecrapouille/Robotik/blob/master/doc/reference/scenario-file.md`),
never copy them. doc/reference/glossary.md links each RobotIK word to the
RobotIK glossary and defines only the Python words.

## Diagrams

A class diagram, a sequence of calls or a flow is a Mermaid block
(` ```mermaid `: `classDiagram`, `sequenceDiagram`, `flowchart`): GitHub
draws it. Show what a reader needs, not every method. Never ASCII art (a
file tree stays a text block).

## Line breaks

One paragraph per line: never break a sentence over several lines, whatever its length (no wrap at 80 or 120 columns). A list item is one line too. This holds for every Markdown file (README.md, doc/, CHANGELOG.md, the README of a folder). Code, code blocks and tables keep their own line breaks; docstrings follow the line length of the code (120).

## Writing rules (from ASD-STE100, kept for French readers)

- **One word, one meaning; one meaning, one word.** doc/reference/glossary.md
  is the dictionary: a run is never a "test", an assertion never a
  "check" in prose (`Check` is the Python class of the verdict of one
  assertion), a backend never a "driver".
- **Short sentences**: 20 words at most in a procedure, 25 in an
  explanation. One idea per sentence.
- **One instruction per sentence**, imperative, the condition first: "If
  the run fails, read `result.failures`."
- **Active voice** in procedures.
- **No idioms, no phrasal verbs**: "start", not "kick off".
- **Three nouns in a row at most.**
- **Keep the articles** (the, a). (AGENTS.md and skills stay telegraphic.)
- **One topic per paragraph. The warning before the step.**

## Signs of machine writing (remove them)

- Words: delve, tapestry, testament, pivotal, crucial, vital, key (as an
  adjective), underscore, highlight, showcase, leverage, robust (except its
  technical sense), seamless, powerful, comprehensive, intricate, landscape,
  enhance, foster, "serves as", "stands as", "offers", simply, just, easy.
- Patterns: "not X but Y"; groups of three for rhythm; run-ups; closers
  that repeat the point; a first sentence that repeats the heading;
  sentences about the page itself; "-ing" tails; stacked hedges.
- Layout: no emoji in body text; no signpost headings ("Key takeaways");
  bold only for the one word a reader must not miss; no "**Label:** text"
  lists; prose first, a list for a real enumeration, a table for a real
  comparison.

## Docstrings

Google style (`Args:`, `Returns:`, `Raises:`, `Example:`), read by `help()`,
IDEs and a future Sphinx/mkdocstrings site. Type hints on every public
signature: the docstring does not repeat the types. A docstring says what
the code cannot say; repeating the name is not a docstring.

| Question | The docstring says |
|----------|--------------------|
| Why? | which problem it solves |
| When? | when to use it, and the other function to use instead |
| How? | its observable behaviour: what it starts, blocks on, writes |
| Guarantees? | side effects, what it owns, what stays unchanged on error |
| Limits? | what it does not do yet |

- Every public module, class and function has a docstring; every public
  class and top-level function has an `Example:` block that a test runs
  (same code, same file names).
- The first line is one sentence for `help()` lists, in the imperative for
  a function ("Play a scenario and return its result."), a noun phrase for
  a class ("The result of one run.").
- Python takes bare floats: give the unit in brackets the first time
  (`time: Seconds since the reset (s).`); SI units always (m, rad, s).
- Name the RobotIK file or page when a value comes from there ("the
  `timeout` of the scenario file").
- Errors: every exception a user can meet is in `Raises:` with its cause
  and its fix.
- Prefer the everyday word, keep the technical one once in brackets.

## Checks before a commit

- Every tutorial step, example and quoted output is run for real against a
  built RobotIK (`../Robotik/build/linux-gcc-debug/bin`) and pasted, not
  invented. Scenarios of the tutorials: the HelloWorld package of the
  RobotIK build (`lib/robotik/plugins/HelloWorld`) and the fixture
  `tests/Plugin/fixtures/scenarios_only` of RobotIK.
- Never invent a call: check `pyrobotik/__init__.py` (`__all__`) and the
  signature. Mark future work as future (ROADMAP.md), never as available.
- `python3 tools/check_links.py` passes; `python3 -m pytest` passes.
- Fresh reader pass: reread each new page as a student who opened the
  repository an hour ago. Is the first paragraph a problem they have? Is
  every robotics word defined or linked? Can they run what the page shows?
