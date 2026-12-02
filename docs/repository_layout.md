# Repository layout

This document describes the repository's folder layout, from the top-level layout to the internal layout of each folder.

## Layout

```text
ACCESS-Arequipa/
├── data/            # Methodology, architecture and platform data
├── docs/            # Knowledge base
├── src/             # Source code of the platform
├── slides/          # Code that generates the HTML presentations
├── dist/            # Generated output (not tracked by git)
└── pyproject.toml   # uv project definition and dependencies
```

### data/

Holds all data in the repository. The YAML files stored on `data/management`and `data/architecture`are the single source of truth for the presentations on `slides`. The data stored on `data/platform` is the input for the simulation.

```text
data/
├── management/      # Objectives, WBS and schedule
├── architecture/    # Components and design decisions
└── platform/        # SUMO network, GPS traces and bus routes
```

### docs/

Holds the knowledge base, made of documents that apply to the whole repository.

```text
docs/
├── repository_layout.md
├── coding_standards.md
└── math_formulation.md
```

### src/

Holds the source code of the platform, managed by uv as a single project. Each folder is an importable package.

```text
src/
└── {module}/        # Placeholder
    └── __init__.py
```

### slides/

Holds the code that reads `data/management` and `data/architecture`to renders the HTML presentations. There is two presentation, `slides/management` aims to show the progress of the project and `slides/architecture` is the software engineering presentation that explains how the platform is designed.

```text
slides/
├── management/      # Methodology presentation
└── architecture/    # Software engineering presentation
```