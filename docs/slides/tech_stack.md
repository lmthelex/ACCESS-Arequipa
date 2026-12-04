# Tech stack of the slides sites

This document covers the tech stack of the management slides site and why each tool was chosen. The site is static and read-only. It must work like a slide deck.

## Overview

| Layer | Tool | Purpose |
|-------|------|---------|
| Web framework | Astro | Builds the static site and loads the YAML data |
| Package manager and script runner | Bun | Installs packages, runs scripts and runs tests |
| Runtime | Node 24 LTS (Krypton) | Runs Astro, for the dev server, the build and the checks |
| UI library | React | Renders interactive islands (only the Gantt chart for now) |
| Data validation | Zod | Checks each YAML entry against a schema |
| Language | TypeScript | Adds static types, in strict mode |
| Styling | Tailwind CSS | Styles the pages, with design tokens as CSS variables |
| Linter and formatter | Biome | Lints and formats the code |

## Astro

**Role.** Astro builds the site as static HTML. Its content collections load the YAML files in `data/management` with the built-in `file()` loader. The collections are defined in `slides/management/src/content.config.ts`.

Two behaviors of the dev server are requirements of the pilot:

1. Editing a YAML file in `data/management` reloads the page, so the slides always show the current data. In dev mode the `file()` loader reloads the entries of a file when it changes.
2. The port comes from the `SLIDE_PORT` variable in the `.env` file at the root of the repository. `slides/management/astro.config.mjs` reads it with Vite's `loadEnv()` helper, pointed at the repository root, and sets Astro's `server.port` option, which the dev server and the preview server both use.

**Why.** Astro renders pages to HTML at build time and sends JavaScript only for the components that need it. Content collections give typed data and schema validation in one place, so the pages never parse YAML themselves.

**Known risk.** The `file()` loader expects a list of entries, each with a unique `id`, or an object whose keys are the IDs. A file wrapped in a single key would be read as one entry named after that key. The conventions in [data_files.md](data_files.md) avoid this. Also, after a schema change the dev server needs a restart.

## Bun

**Role.** Bun installs the packages listed in `package.json`, records the exact versions in `bun.lock`, and runs the scripts in `package.json`. It also runs the tests with `bun test`.

Bun does not run Astro itself. By default, `bun run` runs a package executable with Node when its shebang names `node`, and Astro's command line entry does. The scripts never pass the `--bun` flag, which would force Bun's runtime instead.

**Why.** One tool covers installing, running scripts and testing. Packages are installed with `bun install --frozen-lockfile`, so the text lockfile `bun.lock` gives every contributor the same versions.

**Known risk.** The tests run with `bun test`, so they run on Bun's runtime and not on Node. Code that the tests cover should not depend on behavior that only one of the two runtimes has.

## Node

**Role.** Node 24, the LTS line named Krypton, runs Astro, which covers the dev server, the build, the preview server and `astro check`. It must be installed together with Bun.

**Why.** It is the most stable choice. Node 24 has been an LTS line longer than Node 26, it is well inside the Node range that Astro supports, and Arch Linux ships it as a pinned package. Astro's own guide for Bun warns that using Bun with Astro may reveal rough edges, and that some integrations may not work as expected. Running Astro on Node avoids this, while Bun keeps managing packages and scripts.

**Known risk.** Two tools must be installed and kept up to date. When Krypton approaches its end of life, the project must move to a newer LTS line that Astro supports, and update this document. The steps are in [installation.md](installation.md#install-node).

## React

**Role.** React is used only for interactive islands. The Gantt chart in the Schedule tab is the only planned React component. Every other part of the site is an Astro component rendered to static HTML.

**Why.** The Gantt chart needs interaction in the browser, and Astro hydrates React components as islands through the `@astrojs/react` integration. Keeping React to islands keeps the rest of the site free of client JavaScript.

**Known risk.** A React component could be tempted to load data on its own. Components receive their data as props from `src/lib/data.ts` and never read files directly.

## Zod

**Role.** Zod defines one schema per data file in `src/lib/schemas.ts`. Astro checks every entry against its schema when it loads a collection.

**Why.** Astro re-exports Zod from `astro/zod` (Zod 4), so it is not installed separately and always matches the version Astro expects. The schemas also produce the TypeScript types of the entries.

**Known risk.** Importing from `zod` instead of `astro/zod` could pull in a second copy of Zod with a different version. All schema code imports from `astro/zod`.

## TypeScript

**Role.** All code is TypeScript. The `tsconfig.json` extends Astro's `astro/tsconfigs/strictest` preset. Type checking runs with `astro check`, which also checks inside `.astro` files.

**Why.** Strict types catch wrong field names and missing data before the site is built. The types of collection entries come from the Zod schemas, so data and code stay in step.

**Known risk.** The strictest preset reports more errors than the default, which can slow early work. There is no fallback, since strict mode is a decision.

## Tailwind CSS

**Role.** Tailwind CSS styles the pages with utility classes. Design tokens such as colors, fonts and spacing are CSS variables, so the pages and the future diagrams share one look. Every view is designed on a fixed canvas with a 16 by 9 aspect ratio that scales to fit the browser window. The canvas size comes from `SLIDE_RESOLUTION` in the `.env` file at the root of the repository, and `astro.config.mjs` checks it. The scaling keeps the canvas whole, so the page never scrolls horizontally. Content that does not fit becomes several slides within its tab. Only the Gantt chart panel in the Schedule tab may scroll horizontally, inside its own panel.

**Why.** Utility classes keep styles next to the markup they affect. CSS variables can be read by any renderer, including diagram libraries that do not use Tailwind. Astro adds Tailwind through its official Vite plugin (`astro add tailwind`).

**Known risk.** Long class lists can make templates harder to read. Repeated patterns belong in shared components.

## Biome

**Role.** Biome lints and formats the code. `biome check` runs the formatter, the linter and assist actions in one pass, and `biome check --write` applies the safe fixes. Its settings live in `biome.json`.

**Why.** One tool and one config file cover both linting and formatting.

**Known risk.** Biome's support for `.astro` files is experimental and opt-in. Without full support, Biome only partly understands `.astro` files and some lint rules may report false positives. Full support is turned on in `biome.json` with `html.experimentalFullSupportEnabled`, which is off by default. Formatting the HTML parts also needs the HTML formatter, which is off by default too. This is the shape that Biome's documentation shows.

```json
{
  "html": {
    "experimentalFullSupportEnabled": true,
    "formatter": {
      "enabled": true
    }
  }
}
```

## Commands

Run every command from `slides/management`.

| Command | Action |
|---------|--------|
| `bun install --frozen-lockfile` | Installs the packages exactly as recorded in `bun.lock` |
| `bun run dev` | Starts the dev server on the port set by `SLIDE_PORT` |
| `bun run build` | Builds the static site into `dist/management` at the repository root |
| `bun run preview` | Serves the built site, to check it before sharing |
| `bun run validate` | Checks the data files against the validation rules (planned) |
| `bun run check` | Runs type checking, Biome, the data validation and the tests (planned) |
| `bun astro ...` | Runs Astro CLI commands such as `astro add` or `astro check` |
| `bun astro -- --help` | Shows the help of the Astro CLI |

## How the pieces fit

Data moves in one direction, from the YAML files to the pages. Paths under `src/` are relative to `slides/management`.

```mermaid
flowchart TD
  A["data/management/*.yaml"] --> B["src/content.config.ts<br/>content collections"]
  B --> C["src/lib/schemas.ts<br/>Zod schemas"]
  C --> D["src/lib/validate.ts<br/>rules across files"]
  D --> E["src/lib/data.ts<br/>joins the data"]
  E --> F["pages and components"]
```

The steps are these:

1. The content collections in `src/content.config.ts` load each YAML file in `data/management` with the `file()` loader.
2. Each entry is checked against its Zod schema in `src/lib/schemas.ts`.
3. The rules across files in `src/lib/validate.ts` check that the files agree with each other. The rules are listed in [data_files.md](data_files.md#validation-rules). The same checks run from the command line with `bun run validate`, through `scripts/validate.ts`.
4. `src/lib/data.ts` joins the collections into the shapes the pages need. For example, the Traceability tab groups the work packages by their `objective` field.
5. Pages and components render that data. Components never read files directly.

## For the future

The tools below are planned for `slides/architecture`, which will render software diagrams. None of them is in use yet, and none is installed.

| Tool | Planned purpose |
|------|-----------------|
| React Flow with ELK auto layout | Draggable diagrams with automatic layout |
| `@dbml/core` | Data models written in DBML |
| Structurizr CLI | Exports C4 models to JSON (it is a Java application, so it needs Java) |
| Mermaid | Class and sequence diagrams |

These diagrams will use the same design tokens as the management site, so both sites share one look.
