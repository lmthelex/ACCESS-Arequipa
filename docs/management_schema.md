# Management data schema

This document defines the YAML files in `data/management` that feed the management presentation. Every entry has a unique ID, and files reference each other through those IDs.

## Structure

```text
data/management/
├── general_objective.yaml
├── research/
│   ├── questions.yaml
│   ├── objectives.yaml
│   └── evaluation.yaml
├── engineering/
│   ├── objectives.yaml
│   └── requirements.yaml
├── wbs.yaml
└── traceability.yaml
```

## ID conventions

| Prefix | Meaning                        | File                          |
|--------|--------------------------------|-------------------------------|
| GO     | General objective              | general_objective.yaml        |
| RQ     | Research question              | research/questions.yaml       |
| RO     | Research objective             | research/objectives.yaml      |
| REC    | Research evaluation            | research/evaluation.yaml      |
| EO     | Engineering objective          | engineering/objectives.yaml   |
| ESR    | Engineering system requirement | engineering/requirements.yaml |
| WP-R   | Research work package          | wbs.yaml                      |
| WP-E   | Engineering work package       | wbs.yaml                      |

### Relationships

There is only one General objective and it is split into several Research questions or Engineering objectives. The former one is divided into Research objectives and the latter one is divided into Engineering system requirements.

```text
GO
├── RQ → RO → REC
└── EO → ESR
```

## Files

### general_objective.yaml

```yaml
id: GO
statement: "..."
```

### research/questions.yaml

```yaml
questions:
  - id: RQ1
    statement: "..."
```

### research/objectives.yaml

```yaml
objectives:
  - id: RO1
    question: RQ1 # references a research question
    color: green # color value; red or yellow or green 
    statement: "..."
```

### research/evaluation.yaml

```yaml
criteria:
  - id: REC1
    objective: RO1 # references a research objective
    metric: "..."
    method: "..."
    target: "..."
```

### engineering/objectives.yaml

```yaml
objectives:
  - id: EO1
    color: green # color value; red or yellow or green 
    statement: "..."
```

### engineering/requirements.yaml

```yaml
requirements:
  - id: ESR1
    objective: EO1 # references an engineering objective
    type: functional # functional or non-functional
    statement: "..."
    acceptance: "..."
```

### wbs.yaml

The schedule lives here. Each work package has its own dates and dependencies, and the Gantt chart is generated from them.

```yaml
branches:
  - id: R
    name: Research
    work_packages:
      - id: WP-R1
        color: green
        package: "..."
        start: YYYY-MM-DD
        end: YYYY-MM-DD
        deliverable: "..."
        depends_on: [] # list of work package IDs
  - id: E
    name: Engineering
    work_packages:
      - id: WP-E1
        color: green
        package: "..."
        start: YYYY-MM-DD
        end: YYYY-MM-DD
        deliverable: "..."
        depends_on: [] # list of work package IDs
```

### traceability.yaml

```yaml
links:
  - objective: RO1 # RO or EO ID
    work_packages: [WP-R1]
```
