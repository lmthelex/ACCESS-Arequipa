# Repository layout

This document describes the repository's folder layout, from the top-level layout to the internal layout of each folder.

Git does not track empty folders, so a clone of the repository does not have the folders marked as empty below. Folders that git ignores are marked as not tracked by git.

## Layout

```text
ACCESS-Arequipa/
├── .github/
│   └── workflows/
│       └── deploy-management.yml   # Checks, builds and deploys the management site
├── .vscode/            # Editor settings, recommended extensions and the launch configuration of the dev server
├── data/               # Data of the project, the source of the sites, and local data
├── docs/               # Knowledge base, organized by area
├── sites/              # Code of the sites
├── src/                # Source code of the platform and experiment code
├── dist/               # Generated output, not tracked by git
├── .env.example        # Template of the .env file that the sites read
├── .gitignore          # Files and folders git does not track
├── CLAUDE.md           # Instructions for Claude
├── LICENSE
├── README.md
├── pyproject.toml      # uv project definition, the Poe tasks, and the settings of Ruff and Pyright
└── uv.lock
```

### data/

Holds the data of the whole project.

- `data/architecture` holds the components and design decisions of the platform.
- `data/experiments` holds the data of the experiments, with one folder per experiment named after it, laid out as [Data](experiment_template.md#data) describes. Git ignores it because it may contain sensitive data.
- `data/management` holds the YAML files that are the single source of truth for the management site. [data_files.md](../sites/data_files.md) defines their fields and the validation rules.
- `data/platform` holds the data of the platform, such as the SUMO network, GPS traces and bus routes. Git ignores it because it may contain sensitive data.

```text
data/
├── architecture/                # Components and design decisions (empty)
├── experiments/                 # Experiment data, not tracked by git
│   └── <name>/                  # Data of one experiment
│       ├── settings/            # Credentials and settings that the tasks read
│       ├── inputs/              # Raw data, one folder per source
│       └── outputs/             # One folder per task, and conclusions written by hand
├── management/
│   ├── general_objective.yaml   # The general objective
│   ├── research/
│   │   ├── questions.yaml       # Research questions
│   │   └── objectives.yaml      # Research objectives
│   ├── engineering/
│   │   └── objectives.yaml      # Engineering objectives
│   └── wbs.yaml                 # Work packages, with their dates, dependencies and progress
└── platform/                    # SUMO network, GPS traces and bus routes, not tracked by git
```

### docs/

Holds the knowledge base, organized by area.

- `docs/experiments` holds one public document per experiment, written from the [experiment template](experiment_template.md) and adapted to the needs of the experiment.
- `docs/general` holds the documents that apply to the whole repository, and the [README](../../README.md) indexes them.
- `docs/platform` holds the documents of the platform.
- `docs/sites` holds the documents of the sites, and the [README](../../README.md) indexes them.

```text
docs/
├── experiments/                 # One public document per experiment, named <name>.md
├── general/
│   ├── repository_layout.md     # This document
│   └── experiment_template.md   # Template of every experiment document
├── platform/
│   └── coding_standards.md      # Rules for the Python code of the platform and the experiments
└── sites/
    ├── installation.md          # Tools and environment variables
    ├── tech_stack.md            # Tools, commands and data flow of the site
    ├── deploy.md                # Checks, build and publication on GitHub Pages
    ├── data_files.md            # YAML files and validation rules
    └── coding_standards.md      # Rules for the code of the site
```

### sites/

Holds the sites.

- `sites/management` is the documentation site, which renders the YAML files in `data/management`. It has two sections. The management documentation shows the plan and the progress of the project. The software documentation explains how the platform is designed, and the site shows it as not available while it has no pages.
- `sites/platform` is the frontend of the platform.

```text
sites/
├── management/
│   ├── .gitignore           # Files of the site that git does not track
│   ├── astro.config.mjs     # Reads .env, sets the base path, the port and the output folder
│   ├── biome.json           # Linter and formatter settings
│   ├── package.json         # Packages and scripts
│   ├── bun.lock
│   ├── tsconfig.json
│   ├── public/              # Favicons
│   ├── scripts/
│   │   ├── validate.ts      # Checks the data files against the validation rules
│   │   └── checkLayout.ts   # Checks every page in a browser at five window widths
│   └── src/
│       ├── content.config.ts   # Loads the YAML files of data/management
│       ├── pages/
│       │   ├── index.astro     # Welcome page
│       │   └── management/     # One page per tab, Methodology, Generalities, WBS and Schedule
│       ├── layouts/            # BaseLayout, and DocsLayout with the top bar, panel and table of contents
│       ├── components/
│       │   ├── shell/          # Top bar, left panel and table of contents
│       │   ├── shared/         # Components of more than one tab
│       │   ├── generalities/   # Components of the Generalities tab
│       │   ├── wbs/            # Components of the WBS tab
│       │   ├── schedule/       # The Gantt chart, the only React island
│       │   └── starwind/       # Copies of the Starwind UI components
│       ├── lib/                # Schemas, validation, data joins, IDs, dates, confidence labels, Gantt rows, tables of contents and navigation, with their tests
│       └── styles/
│           ├── global.css      # Design tokens
│           └── grid.css        # Carbon 2x Grid
└── platform/                   # Frontend of the platform (empty)
```

### src/

Holds the source code of the platform and the experiment code.

- `src/experiments` holds self-contained experiment code, with one folder per experiment named after it, laid out as [Source code](experiment_template.md#source-code) describes. It is not part of the platform packages, and platform code never imports it.
- `src/platform` holds the source code of the platform, managed by uv as a single project, with each folder an importable package.

```text
src/
├── experiments/      # Self-contained experiment code, not part of the platform packages
│   └── <name>/       # Code of one experiment
│       ├── common/   # Modules that two or more tasks of the experiment use
│       └── <task>/   # One Poe task, with its entry main.py and its own modules
└── platform/         # Source code of the platform (empty)
```

### dist/

Holds the output of the builds and checks of the sites. Git ignores it.

```text
dist/
├── management/   # The built management site
└── layout/       # Screenshots of the layout check
```
