# Experiment template

This document defines the template of the experiment documents, explains each of its sections, and sets how the scripts of an experiment run. An experiment document lives in `docs/experiments/<name>.md`, its code in `src/experiments/<name>/`, and its data in `data/experiments/<name>/`, which git ignores.

## Use of the template

An experiment document starts as a copy of the block in [Template](#template), saved as `docs/experiments/<name>.md`, where `<name>` is the snake_case name of the experiment. [Sections](#sections) describes the content of each section of the template.

The template is flexible. A document adds, merges, renames or removes sections according to the needs of its experiment, and keeps the header table and the Generalities section.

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

## Generalities

### Problem

### Data inputs

### Data outputs

## Method

## Results

## Limitations

## Conclusion
````

## Sections

| Section | Content |
|---------|---------|
| Header table | The name of the experiment, its status, and the folders of its code and data. The status is proposed, running or concluded |
| Generalities | What the experiment is meant to achieve and why it is needed, in one or two paragraphs |
| Problem | The question the experiment answers. The hypothesis is optional, and states the expected answer so the results can confirm or reject it |
| Data inputs | The data the experiment takes, the kind of each source, the authorization that grants access, and what the data contains at attribute level. Where raw data and outputs live inside `data/experiments/<name>/`, which personal data they hold, and how that data is protected. The Poe tasks to run on the data, in order, each with its command `uv run poe <name>_<script>` |
| Data outputs | The files the experiment generates in `data/experiments/<name>/`, and what each one holds |
| Method | The approach and the reasons for choosing it over the alternatives considered, followed by numbered steps detailed enough to repeat the experiment |
| Results | Findings in generic terms. Each finding is exploratory and names the output file in `data/experiments/<name>/` it comes from |
| Limitations | What the results cannot show and why |
| Conclusion | What the experiment shows and what it changes in the project |

## Running the scripts

Every script of an experiment runs through a Poe task defined in `pyproject.toml`. The tasks of all experiments belong to the group `experiments`, and the name of each task starts with the name of its experiment.

```toml
[tool.poe.groups.experiments]
heading = "Experiments"

[tool.poe.groups.experiments.tasks]
<name>_<script>.help = "<What the script does>"
<name>_<script>.cmd  = "python src/experiments/<name>/<script>.py"
```

A task runs from the repository root with `uv run poe <name>_<script>`, and `uv run poe` alone lists every task. The Data inputs section of the document names the tasks to run, in order.