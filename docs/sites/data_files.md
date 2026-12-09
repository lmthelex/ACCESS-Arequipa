# Data files of the management site

This document defines the YAML files in `data/management` that feed the management site, and the rules that check them. 

## Conventions

These conventions apply to every data file:

1. Every data file is a top-level YAML list. Each item is one entry with a unique `id` and files reference each other through that unique `id`.
2. Wrapper keys are not allowed. A file that starts with `objectives:` followed by a list is invalid.
3. Files reference each other only through IDs.
4. Dates use the format `DD-MM-YYYY`.
5. Work happens Monday to Friday, and the plan assumes 5 working hours per day. A comment after `end` that states the duration is allowed and ignored.
6. `color` expresses confidence and takes one of three values: `green` means high; `yellow` means medium; and `red` means low.
7. Comments that group entries, such as `# RQ1`, are allowed and ignored.

## Structure

```text
data/management/  
├── engineering/
│   └── objectives.yaml  
├── research/
│   ├── questions.yaml
│   └── objectives.yaml
├── general_objective.yaml
└── wbs.yaml
```

## ID conventions

| Prefix | Meaning | File | Pattern | Example |
|--------|---------|------|---------|---------|
| GO | General objective | `general_objective.yaml` | `^GO$` | `GO` |
| RQ | Research question | `research/questions.yaml` | `^RQ\d+$` | `RQ1` |
| RO | Research objective | `research/objectives.yaml` | `^RO\d+\.\d+$` | `RO1.2` |
| EO | Engineering objective | `engineering/objectives.yaml` | `^EO\d+$` | `EO4` |
| WP-R | Research work package | `wbs.yaml` | `^WP-R\d+\.\d+\.\d+$` | `WP-R1.2.3` |
| WP-E | Engineering work package | `wbs.yaml` | `^WP-E\d+\.\d+$` | `WP-E4.2` |

An ID carries the ID of its parent. In a research objective ID such as `RO1.2`, the first number is its research question (`RQ1`) and the second counts the objectives of that question. A research work package ID such as `WP-R1.2.3` belongs to the research objective `RO1.2`, and its last number counts the packages of that objective. An engineering work package ID such as `WP-E4.2` belongs to the engineering objective `EO4`.

### Relationships

There is only one general objective. It is split into several research questions and several engineering objectives. Each research question is divided into research objectives. Each research objective and each engineering objective is reached through one or more work packages, and each work package serves exactly one objective.

```text
GO
├── RQ ── RO ── WP-R
└── EO ── WP-E
```

## Files

### general_objective.yaml

The file `data/management/general_objective.yaml` holds the general objective of the project. It is a one-item list, and its entry has the id `GO`.

```yaml
- id: GO
  statement: "..."
```

ID pattern is `GO`.

| Field | Type | Required | Meaning |
|-------|------|----------|---------|
| `id` | string | yes | Always `GO` |
| `statement` | string | yes | Text of the general objective |

### research/questions.yaml

The file `data/management/research/questions.yaml` lists the research questions.

```yaml
- id: RQ1
  statement: "..."
```

ID pattern is `RQ<q>`, for example `RQ1`.

| Field | Type | Required | Meaning |
|-------|------|----------|---------|
| `id` | string | yes | Unique ID of the research question |
| `statement` | string | yes | Text of the research question |

### research/objectives.yaml

The file `data/management/research/objectives.yaml` lists the research objectives. Each objective answers part of one research question. Entries are grouped by question, with a comment before each group.

```yaml
# RQ1
- id: RO1.1
  question: RQ1
  color: green
  statement: "..."
```

ID pattern is `RO<q>.<o>`, where `q` is the number of the research question and `o` counts the objectives of that question. For example `RO1.2`.

| Field | Type | Required | Meaning |
|-------|------|----------|---------|
| `id` | string | yes | Unique ID of the research objective |
| `question` | string | yes | ID of the research question it belongs to |
| `color` | string | yes | Confidence: `green`, `yellow` or `red` |
| `statement` | string | yes | Text of the research objective |

### engineering/objectives.yaml

The file `data/management/engineering/objectives.yaml` lists the engineering objectives.

```yaml
- id: EO1
  color: green
  statement: "..."
```

ID pattern is `EO<o>`, for example `EO1`.

| Field | Type | Required | Meaning |
|-------|------|----------|---------|
| `id` | string | yes | Unique ID of the engineering objective |
| `color` | string | yes | Confidence: `green`, `yellow` or `red` |
| `statement` | string | yes | Text of the engineering objective |

### wbs.yaml

The file `data/management/wbs.yaml` holds the work breakdown structure, and the schedule lives here. It is a flat list of work packages. Each work package has its own dates and dependencies, and the Gantt chart is generated from them.

Each work package serves exactly one objective, named in its `objective` field. A work package whose objective is an `RO` belongs to research, and one whose objective is an `EO` belongs to engineering. The order of entries in the file keeps the grouping, with research packages first and then engineering packages, each grouped by objective.

```yaml
- id: WP-R1.1.2
  objective: RO1.1
  color: yellow
  package: "..."
  start: 14-01-2027
  end: 20-01-2027  # 5 days, 25 h
  deliverable: "..."
  progress: 40
  depends_on: [WP-R1.1.1, WP-R1.2.3]
```

ID pattern is `WP-R<q>.<o>.<w>` for research packages, for example `WP-R1.2.3`, and `WP-E<o>.<w>` for engineering packages, for example `WP-E4.2`.

| Field | Type | Required | Meaning |
|-------|------|----------|---------|
| `id` | string | yes | Unique ID of the work package |
| `objective` | string | yes | ID of the one research or engineering objective it serves |
| `color` | string | yes | Confidence: `green`, `yellow` or `red` |
| `package` | string | yes | Description of the work |
| `start` | date | yes | First working day of the package |
| `end` | date | yes | Last working day of the package |
| `deliverable` | string | yes | What the package produces |
| `progress` | number | yes | Percent of the package done, from 0 to 100. Decimals are allowed. Every package starts at 0 |
| `depends_on` | list of strings | yes | IDs of the work packages that must end first, or `[]` if none |

## Validation rules

Every field has the type given in its file's table, and every required field is present. The validation rules are listed below.

| Identifier | Rule |
|-----|------|
| `VAL-DATA-1` | IDs are unique within each file. |
| `VAL-DATA-2` | Every `id` matches the pattern of its file, as given in the [ID conventions](#id-conventions) table. |
| `VAL-DATA-3` | `general_objective.yaml` has exactly one entry, and its `id` is `GO`. |
| `VAL-DATA-4` | The `question` of every research objective is the ID of an existing research question. |
| `VAL-DATA-5` | The `question` of every research objective matches its ID. A research objective `RO<q>.<o>` has the question `RQ<q>`. |
| `VAL-DATA-6` | The `objective` of every work package is the ID of an existing research objective or engineering objective. |
| `VAL-DATA-7` | The `objective` of every work package matches its ID. A research package `WP-R<q>.<o>.<w>` has the objective `RO<q>.<o>`, and an engineering package `WP-E<o>.<w>` has the objective `EO<o>`. |
| `VAL-DATA-8` | Every item in `depends_on` is the ID of an existing work package. |
| `VAL-DATA-9` | The dependencies in `wbs.yaml` have no cycles. A work package that depends on itself counts as a cycle. |
| `VAL-DATA-10` | The `start` of every work package is on or before its `end`. |
| `VAL-DATA-11` | Every work package starts after each of its dependencies ends. Its `start` is later than the `end` of every package in its `depends_on`. |
| `VAL-DATA-12` | The `start` and `end` of every work package fall on a working day, Monday to Friday. |
| `VAL-DATA-13` | Every `color` in research objectives, engineering objectives and work packages is `green`, `yellow` or `red`. |
| `VAL-DATA-14` | The `progress` of every work package is between 0 and 100, both included. |

