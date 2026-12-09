# Repository layout

This document describes the repository's folder layout, from the top-level layout to the internal layout of each folder.

Some folders are planned and hold no files. Git does not track empty folders, so a clone of the repository does not have them. They are marked as planned below.

## Layout

```text
ACCESS-Arequipa/
├── .github/
│   └── workflows/
│       └── deploy-management.yml   # Checks, builds and deploys the management site
├── .vscode/            # Editor settings and recommended extensions
├── data/               # Data of the project, the source of the sites
├── docs/               # Knowledge base
├── sites/              # Code of the documentation sites
├── src/                # Planned: source code of the platform
├── dist/               # Generated output, not tracked by git
├── .env.example        # Template of the .env file that the sites read
├── CLAUDE.md           # Instructions for Claude
├── LICENSE
├── README.md
├── pyproject.toml      # uv project definition and the Poe tasks of the sites
└── uv.lock
```

### data/

Holds the data of the project. The YAML files in `data/management` are the single source of truth for the management site. [data_files.md](sites/data_files.md) defines their fields and the validation rules.

```text
data/
├── management/
│   ├── general_objective.yaml   # The general objective
│   ├── research/
│   │   ├── questions.yaml       # Research questions
│   │   └── objectives.yaml      # Research objectives
│   ├── engineering/
│   │   └── objectives.yaml      # Engineering objectives
│   └── wbs.yaml                 # Work packages, with their dates, dependencies and progress
├── architecture/                # Planned: components and design decisions
└── platform/                    # Planned: SUMO network, GPS traces and bus routes
```

### docs/

Holds the knowledge base. The documents of the management site are in `docs/sites`, and the [README](../README.md) indexes them.

```text
docs/
├── repository_layout.md     # This document
├── sites/
│   ├── installation.md      # Tools and environment variables
│   ├── tech_stack.md        # Tools, commands and data flow of the site
│   ├── deploy.md            # Checks, build and publication on GitHub Pages
│   ├── data_files.md        # YAML files and validation rules
│   └── coding_standards.md  # Rules for the code of the site
└── platform/                # Planned: documentation of the platform
```

### sites/

Holds the documentation sites, which render the YAML files in `data`. `sites/management` is the management documentation, which shows the plan and the progress of the project. `sites/architecture` is planned as the software documentation, which will explain how the platform is designed.

```text
sites/
├── management/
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
│       │   └── management/     # One page per tab: Methodology, Generalities, WBS and Schedule
│       ├── layouts/            # BaseLayout, and DocsLayout with the top bar, panel and table of contents
│       ├── components/
│       │   ├── shell/          # Top bar, left panel and table of contents
│       │   ├── shared/         # Components of more than one tab
│       │   ├── generalities/   # Components of the Generalities tab
│       │   ├── wbs/            # Components of the WBS tab
│       │   ├── schedule/       # The Gantt chart, the only React island
│       │   └── starwind/       # Copies of the Starwind UI components
│       ├── lib/                # Schemas, validation, data joins, dates, Gantt rows and navigation, with their tests
│       └── styles/
│           ├── global.css      # Design tokens
│           └── grid.css        # Carbon 2x Grid
└── architecture/               # Planned: software documentation site
```

### src/

Planned. It will hold the source code of the platform, managed by uv as a single project, with each folder an importable package.

### dist/

Holds the output of the builds and checks of the sites. Git ignores it.

```text
dist/
├── management/   # The built management site
└── layout/       # Screenshots of the layout check
```
