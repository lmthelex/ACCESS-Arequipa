# Tech stack of the slides sites

This document covers the tech stack of the management slides site, why each tool was chosen, and the commands to run, build and test the site. The site is static and read-only. It must work like a slide deck.

## Overview

| Layer | Tool | Purpose | Why |
|-------|------|---------|-----|
| Web framework | Astro | Builds the static site and loads the YAML data with content collections | It sends JavaScript only for the components that need it, and its content collections give typed, validated data in one place |
| Package manager and script runner | Bun | Installs packages, runs the scripts in `package.json` and runs the tests | One tool covers installing, running scripts and testing, and `bun.lock` gives everyone the same versions |
| Runtime | Node 24 LTS (Krypton) | Runs Astro, for the dev server, the build and the checks | It is the most stable Node line that Astro supports, and Astro on Bun's runtime may show rough edges |
| UI library | React | Renders interactive islands (only the Gantt chart for now) | Astro hydrates React islands, and the rest of the site stays free of client JavaScript |
| Data validation | Zod | Checks each YAML entry against a schema | Astro ships it as `astro/zod`, and the schemas also produce the TypeScript types |
| Language | TypeScript | Adds static types, with Astro's strictest preset | Strict types catch wrong field names and missing data before the build |
| Styling | Tailwind CSS | Styles the pages, with design tokens as CSS variables | Styles stay next to the markup, and any renderer can read the tokens |
| Linter and formatter | Biome | Lints and formats the code | One tool and one config file cover both |
| Layout testing | Playwright | Checks every slide in a real browser | Only a real browser, with the real fonts, shows whether the text fits |
| Root task runner | uv with Poe the Poet | Runs the commands of the site from the repository root | uv already manages the Python project at the root, and Poe gives its commands names |

The points to keep in mind are these:

1. Bun does not run Astro itself. `bun run` runs Astro with Node, because the shebang of Astro's command names `node`. The scripts never pass the `--bun` flag. The tests run with `bun test`, so code that they cover must not depend on behavior that only one of the two runtimes has.
2. Node 24 must be installed together with Bun. When Krypton approaches its end of life, the project must move to a newer LTS line that Astro supports, and update this document. The steps are in [installation.md](installation.md#install-node).
3. The `file()` loader expects a list of entries, each with a unique `id`, as [data_files.md](data_files.md) defines. The content store returns the entries sorted by ID, so `src/lib/data.ts` sorts them again in the order of the plan. After a schema change, the dev server needs a restart.
4. Schema code imports Zod from `astro/zod`, never from `zod`, so there is only one copy of Zod.
5. Every view is designed on a fixed canvas with a 16 by 9 aspect ratio, set by `SLIDE_RESOLUTION`, that scales to fit the browser window. The page never scrolls. Content that does not fit becomes several slides within its tab. Only the Gantt chart panel in the Schedule tab scrolls horizontally, inside its own panel.
6. Components receive their data as props from `src/lib/data.ts`. A React island never loads data on its own.
7. Biome's support for `.astro` files is experimental. It is turned on in `biome.json` with `html.experimentalFullSupportEnabled` and the HTML formatter, which are both off by default.
8. Playwright downloads its own Chromium build, once per machine. On Arch Linux it warns that the system is not supported and downloads its Ubuntu build, which works.
9. The dev toolbar of Astro is turned off in `astro.config.mjs`, because it covers the bottom of the slides.

## Commands

The tasks of the management site run from the root of the repository.

| Task | Action |
|------|--------|
| `uv run poe install` | Installs the packages exactly as recorded in `bun.lock`, and the browser of the layout check |
| `uv run poe dev` | Starts the dev server on the port set by `SLIDE_PORT` |
| `uv run poe build` | Builds the static site into `dist/management` at the repository root |
| `uv run poe preview` | Serves the built site, to check it before sharing |
| `uv run poe validate` | Checks the data files against the validation rules |
| `uv run poe check` | Runs type checking, Biome, the data validation and the tests |
| `uv run poe check-layout` | Builds the site and checks the layout of every slide in a browser |

`uv run poe` runs Poe the Poet, a task runner whose tasks are defined in `pyproject.toml`. Each task runs a Bun command inside `slides/management`, so running that command from that folder does the same. Any extra argument passes through, as in `uv run poe dev --background`, and `uv run poe` alone lists the tasks. Each task is described below with the Bun command it runs.

### Install the packages (`install`)

Install the packages of the site, then the Chromium build of Playwright that the layout check uses.

```bash
bun install --frozen-lockfile
bunx playwright install chromium
```

`bun install --frozen-lockfile` installs exactly the versions recorded in `bun.lock`, so everyone gets the same versions. The install fails if `package.json` no longer matches `bun.lock`, instead of changing the lockfile without notice. To add a package on purpose, run `bun add <package>` from `slides/management`. It updates both `package.json` and `bun.lock`, and both files are committed together.

`bunx playwright install chromium` downloads the browser for the Playwright version recorded in `bun.lock`. It downloads it once per machine, and again only when that version changes.

### Run the dev server (`dev`)

Start the dev server.

```bash
bun run dev
```

`bun run dev` starts `astro dev` on Node. Then open `localhost:{SLIDE_PORT}` in your browser. Editing a YAML file in `data/management` reloads the page, so the slides always show the current data. If the file has a syntax error, the dev server logs it in the terminal and keeps showing the last valid data. A change to a Zod schema in `src/lib/schemas.ts` needs a restart of the dev server.

### Build the site (`build`)

Build the static site. The output goes to `dist/management` at the root of the repository, which git ignores.

```bash
bun run build
```

`bun run build` runs `astro build`.

### Preview the site (`preview`)

Serve the built site to check it before sharing.

```bash
bun run preview
```

`bun run preview` runs `astro preview`, on the same port as the dev server.

### Validate the data (`validate`)

Run the data validation after you edit any YAML file in `data/management`. It applies the rules in [data_files.md](data_files.md#validation-rules) without building the site.

```bash
bun run validate
```

`bun run validate` runs `bun scripts/validate.ts`.

### Check the code (`check`)

Run the full check before every commit. It covers type checking, Biome, the data validation and the tests, and it must pass before you commit.

```bash
bun run check
```

`bun run check` runs `astro check`, `biome check .`, `bun run validate` and `bun test` in order, and stops at the first that fails.

### Check the layout (`check-layout`)

Run the layout check after you change a page, a component or the design tokens. It builds the site and checks every slide in the browser at 1920 by 1080, 1366 by 768 and 1280 by 720. It fails when the page scrolls, when an element leaves its slide, or when text is smaller than the smallest size of the design tokens. It saves a screenshot of every slide in `dist/layout` at the root of the repository.

```bash
bun run check:layout
```

`bun run check:layout` runs `astro build` and then `bun scripts/checkLayout.ts`.

## How the pieces fit

Data moves in one direction, from the YAML files to the pages, in five steps. The diagram names each step and the file that does it. Paths under `src/` are relative to `slides/management`.

```mermaid
flowchart TD
  Y["data/management/*.yaml"] --> L["1. Load<br/>src/content.config.ts"]
  L --> E["2. Check entries<br/>src/lib/schemas.ts"]
  E --> F["3. Check across files<br/>src/lib/validate.ts"]
  F --> J["4. Join<br/>src/lib/data.ts"]
  J --> R["5. Render<br/>pages and components"]
  V["uv run poe validate<br/>scripts/validate.ts"] -.-> E
  V -.-> F
```

The steps are these:

1. **Load.** The content collections in `src/content.config.ts` load each YAML file in `data/management` with the `file()` loader.
2. **Check entries.** Each entry is checked against its Zod schema in `src/lib/schemas.ts`.
3. **Check across files.** The rules in `src/lib/validate.ts` check that the files agree with each other. The rules are listed in [data_files.md](data_files.md#validation-rules). `uv run poe validate` runs steps 2 and 3 from the command line, through `scripts/validate.ts`, without building the site.
4. **Join.** `src/lib/data.ts` joins the collections into the shapes the pages need. For example, the Traceability tab groups the work packages by their `objective` field.
5. **Render.** Pages and components render that data. Components never read files directly.

## For the future

The tools below are planned for `slides/architecture`, which will render software diagrams. None of them is in use yet, and none is installed.

| Tool | Planned purpose |
|------|-----------------|
| React Flow with ELK auto layout | Draggable diagrams with automatic layout |
| `@dbml/core` | Data models written in DBML |
| Structurizr CLI | Exports C4 models to JSON (it is a Java application, so it needs Java) |
| Mermaid | Class and sequence diagrams |

These diagrams will use the same design tokens as the management site, so both sites share one look.
