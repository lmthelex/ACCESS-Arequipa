# Experiment template

This document defines the template of the experiment documents, explains each of its sections, and sets how the source code of an experiment is laid out, how its tasks run, and how its data folder is laid out. An experiment is a flexible piece of work that pursues a specific aim without following the research or engineering guidelines. Its document lives in `docs/experiments/<name>.md`, its code in `src/experiments/<name>/`, and its data in `data/experiments/<name>/`, which git ignores.

## Use of the template

An experiment document starts as a copy of the block in [Template](#template), saved as `docs/experiments/<name>.md`, where `<name>` is the snake_case name of the experiment. [Sections](#sections) describes the content of each section of the template.

The template is flexible. A document adds, merges, renames or removes sections according to the needs of its experiment, and keeps the header table and the Problem section.

The repository is public, so an experiment document is written in generic terms. It holds no raw data, personal data, credentials or internal details of third-party systems, such as endpoint paths.

## Template

````markdown
# <Experiment title>

| Field | Value |
| --- | --- |
| Name | `<name>` |
| Status | Proposed, running or concluded |
| Code | `src/experiments/<name>/` |
| Data | `data/experiments/<name>/`, not tracked by git |

## Problem

### Data layout

### Data inputs

### Data outputs

## Planification

### <Phase name>

## Execution

## Results

## Limitations

## Conclusion
````

## Sections

| Section | Content |
|---------|---------|
| Header table | The name of the experiment, its status, and the folders of its code and data. The status is proposed, running or concluded |
| Problem | What the experiment is meant to achieve and why it is needed, and the question it answers. The hypothesis is optional, and states the expected answer so the results can confirm or reject it |
| Data layout | The tree of `data/experiments/<name>/`, laid out as [Data](#data) sets, what each folder and file holds, and how the files are named |
| Data inputs | The data the experiment takes, the kind of each source, the authorization that grants access, what the data contains at attribute level, which personal data it holds, and how that data is protected |
| Data outputs | The files the experiment generates in `data/experiments/<name>/`, and what each one holds |
| Planification | The approach and the reasons for choosing it over the alternatives considered, followed by the phases of the experiment. Each phase has its own subsection with the numbered steps that fulfill it, detailed enough to repeat it |
| Execution | The Poe tasks to run, in order, each with its command `uv run poe <name>_<task>`, and the documentation of the parameters of each task, with their meaning, accepted values and defaults |
| Results | Findings in generic terms. Each finding is exploratory and names the output file in `data/experiments/<name>/` it comes from |
| Limitations | What the results cannot show and why |
| Conclusion | What the experiment shows and what it changes in the project |

## Source code

The code of an experiment lives in `src/experiments/<name>/`. Each Poe task of the experiment has its own folder, and the modules that two or more tasks use live in `common/`.

```text
src/experiments/<name>/
├── common/          # Modules that two or more tasks use
│   └── <module>.py
└── <task>/          # One folder per Poe task
    ├── main.py      # Entry of the task
    └── <module>.py  # Modules that only this task uses
```

| Identifier | Rule |
|------------|------|
| `VAL-EXP-1` | Each Poe task of an experiment has one folder in `src/experiments/<name>/`, with a snake_case name that describes what the task does, such as `har_validation` or `data_download`. |
| `VAL-EXP-2` | The entry of a task is the `main.py` file of its folder. No other module of the experiment runs on its own. |
| `VAL-EXP-3` | A module that one task uses lives in the folder of that task. A module that two or more tasks use lives in `common/`. |
| `VAL-EXP-4` | A task folder holds its modules directly, beside `main.py`, without nested folders. |
| `VAL-EXP-5` | A module in `common/` never imports a module of a task folder, and a task never imports a module of another task folder. |
| `VAL-EXP-6` | Imports between the modules of an experiment start with the name of the experiment, such as `from <name>.common.<module> import <symbol>`. |

### Running the tasks

Every task of an experiment runs through Poe, and is defined in `pyproject.toml`. The tasks of all experiments belong to the group `experiments`. A task is named `<name>_<task>`, where `<task>` is the name of its folder, so the tasks of two experiments never share a name.

```toml
[tool.poe.groups.experiments]
heading = "Experiments"

[tool.poe.groups.experiments.tasks]
<name>_<task>.help = "<What the task does>"
<name>_<task>.cmd  = "python -m <name>.<task>.main"
<name>_<task>.env  = { PYTHONPATH = "src/experiments" }
```

A task runs from the repository root with `uv run poe <name>_<task>`, and `uv run poe` alone lists every task. The Execution section of the document names the tasks to run, in order, and documents their parameters.

The `PYTHONPATH` of a task puts `src/experiments` on the import path of Python, so the modules of an experiment import each other by their full names. Ruff sorts those imports as first-party through its `src` setting, and Pyright resolves them through one execution environment that covers every experiment.

```toml
[tool.ruff]
src = [
    "src/experiments",
]

[tool.pyright]
executionEnvironments = [
    { root = "src/experiments" },
]
```

## Data

The data of an experiment lives in `data/experiments/<name>/`, which git ignores. Its folders separate the files by who writes them.

```text
data/experiments/<name>/
├── settings/        # Credentials and settings that a person writes and the tasks read
├── inputs/
│   └── <source>/    # Raw data of one source
└── outputs/
    ├── <file>.md    # Conclusions that a person writes from the outputs of the tasks
    └── <task>/      # Files that one task writes
```

| Identifier | Rule |
|------------|------|
| `VAL-EXP-7` | `settings/` holds the files that a person writes and the tasks read, such as credentials and the details of a third-party system. Every secret of the experiment lives there, and only the owner of the folder can read it. |
| `VAL-EXP-8` | `inputs/` holds the raw data, in one folder per way of obtaining it, such as the files that a person saves from a browser or the replies that a download task saves. A file in `inputs/` is never edited or overwritten once saved. |
| `VAL-EXP-9` | `outputs/` holds one folder per task that writes files, named after the task. A task writes only in its own folder. |
| `VAL-EXP-10` | The files at the root of `outputs/` hold the conclusions that a person writes from the outputs of the tasks. No task writes them. |