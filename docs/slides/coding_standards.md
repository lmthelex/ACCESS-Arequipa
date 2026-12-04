# Coding standards of the management slides site

This document sets the coding standards for the code in `slides/management`. Other parts of the repository, such as the root `src/`, may follow other standards. Tools enforce every rule they can, so this document only states what tools cannot check.

## How the standards are enforced

`bun run check` runs type checking (`astro check`), Biome, the data validation and the tests (`bun test`). It must pass before every commit. A rule that a tool can check belongs in the configuration, not in this document.

## Rules enforced by configuration

These rules live in configuration files in `slides/management`, which are the reference:

1. TypeScript runs in strict mode through Astro's `astro/tsconfigs/strictest` preset, set in `tsconfig.json`. `astro check` applies it, including inside `.astro` files.
2. Biome is the only linter and formatter, with the settings in `biome.json`. Its support for `.astro` files is experimental and is enabled with `html.experimentalFullSupportEnabled`.

## Written rules

Each rule has an identifier, so code reviews can cite it.

### Naming

| Identifier | Rule |
|------------|------|
| `VAL-CODE-1` | Astro and React component files use PascalCase, such as `Slide.astro` and `Gantt.tsx`. |
| `VAL-CODE-2` | Page files in `src/pages` are lowercase, because their names become URLs. |
| `VAL-CODE-3` | Other TypeScript files use camelCase, such as `schemas.ts` and `validate.ts`. |
| `VAL-CODE-4` | YAML keys keep their snake_case names in TypeScript types. `depends_on` is not renamed to `dependsOn`, because a renaming layer adds code and confusion for no gain. |
| `VAL-CODE-5` | Variables and functions use camelCase. Types and interfaces use PascalCase. |
| `VAL-CODE-6` | Documentation files use snake_case, like the YAML files. |

### Types and validation

| Identifier | Rule |
|------------|------|
| `VAL-CODE-7` | Types for data come from the Zod schemas through `z.infer`. They are never written a second time by hand. |
| `VAL-CODE-8` | `any` is not allowed. Data from outside the code enters as `unknown` and goes through a schema. |
| `VAL-CODE-9` | Invalid data fails the build. There are no silent fallbacks or default values for missing data. |
| `VAL-CODE-10` | A validation error names the file, the entry ID and the broken rule with its identifier from [data_files.md](data_files.md#validation-rules). |

This is an example of a message that follows `VAL-CODE-10`.

```text
wbs.yaml, WP-R1.1.2, VAL-DATA-8, depends_on lists WP-R1.9.9, which is not an existing work package
```

### Data flow and structure

| Identifier | Rule |
|------------|------|
| `VAL-CODE-11` | Data flows one way. YAML files are loaded in `src/content.config.ts`, checked in `src/lib/schemas.ts` and `src/lib/validate.ts`, joined in `src/lib/data.ts`, then passed to pages and from pages to components as props. |
| `VAL-CODE-12` | Components never read files or content collections directly. |
| `VAL-CODE-13` | Date and working-day calculations live only in `src/lib`. Components receive dates ready to display. |
| `VAL-CODE-14` | Components live in `src/components/deck` (slide frame and navigation), in `src/components/shared`, or in the folder of the tab that uses them (`generalities`, `wbs`, `traceability` or `schedule`). |
| `VAL-CODE-15` | Generated folders, such as `.astro/` in `slides/management` and `dist/` at the root of the repository, are never edited by hand. |

### Components and styling

| Identifier | Rule |
|------------|------|
| `VAL-CODE-16` | Components are Astro components by default. A React component is allowed only when the view needs interactivity in the browser, and a comment at the top of its file says why. |
| `VAL-CODE-17` | Every component declares its props with a typed `Props` interface. React components are function components. |
| `VAL-CODE-18` | Styling uses Tailwind classes. Colors, fonts and spacing come only from the design tokens in `src/styles/global.css`, so components contain no hard-coded color values. |
| `VAL-CODE-19` | Slides are designed for the fixed canvas size set by `SLIDE_RESOLUTION` in the `.env` file at the root of the repository. Inside a slide, sizes never use viewport units (`vw`, `vh`), because the whole canvas is scaled to the window. |
| `VAL-CODE-20` | Nothing may overflow a slide horizontally. The only exception is the Gantt panel in the Schedule tab, which scrolls inside its own frame. |

### Tests

| Identifier | Rule |
|------------|------|
| `VAL-CODE-21` | Tests cover the logic in `src/lib` and `scripts`, mainly the validation rules and the date calculations. Every rule in [data_files.md](data_files.md#validation-rules) has at least one test with data that breaks it on purpose. |
| `VAL-CODE-22` | Test files sit next to the code they test and end in `.test.ts`. |
| `VAL-CODE-23` | Components are checked by looking at them in the dev server, not by automated tests. |

### Dependencies

| Identifier | Rule |
|------------|------|
| `VAL-CODE-24` | Every new dependency needs a reason. When it adds a new technology, it is recorded in [tech_stack.md](tech_stack.md). |
| `VAL-CODE-25` | Dependencies are added with `bun add`, or `bun add -d` for development tools. Nothing is installed globally. |
| `VAL-CODE-26` | `bun.lock` is committed together with the change that modified it. |
