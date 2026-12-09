# Deployment of the management site

This document explains how the management site is published on the web, and how the build adapts to the path the site is served under.

## Overview

GitHub Pages publishes the management site at [lmthelex.github.io/ACCESS-Arequipa](https://lmthelex.github.io/ACCESS-Arequipa/). Pages serves the static files that the build writes to `dist/management`. The repository is public, so GitHub Pages is free, and the site is public too.

A GitHub Actions workflow, `.github/workflows/deploy-management.yml`, checks, builds and deploys the site. Nobody deploys by hand. A change reaches the web when it is merged into `main`, and only if every check passes. Otherwise the site keeps its last good version.

## When the workflow runs

| Event | What the workflow does |
|-------|------------------------|
| A push to any branch that changes `sites/management`, `data/management` or the workflow | Checks and builds the site |
| A push to `main` with the same changes | Checks, builds and deploys the site |
| A manual run from the Actions tab of the repository | The same as a push to the chosen branch |

A push to a branch other than `main` deploys nothing, so a broken change shows up as a failed run before the merge. Only one deployment runs at a time, and a deployment that already started is never cancelled.

## Steps of the workflow

The workflow has two jobs, `build` and `deploy`. The `build` job runs these steps in `sites/management`:

1. **Configure Pages.** `actions/configure-pages` reads the Pages settings of the repository and gives the path the site is served under.
2. **Set the base path.** It writes that path, followed by `/`, to the environment of the job as `SITE_BASE`, for every step that follows.
3. **Install Node and Bun.** It installs Node 24, which the site requires, and Bun 1.4.5.
4. **Install the packages.** It runs `bun install --frozen-lockfile`.
5. **Check the code and the data.** It runs `bun run check`, which covers type checking, Biome, the data validation and the tests.
6. **Install the browser of the layout check.** It runs `bunx playwright install --with-deps chromium`, which also installs the system libraries that Chromium needs.
7. **Build and check the layout.** It runs `bun run check:layout`, which builds the site into `dist/management` under the path of step 2, then checks every page in the browser at five window widths.
8. **Keep the layout screenshots.** It attaches the screenshots in `dist/layout` to the run, even when a check fails. They can be downloaded from the run page in the Actions tab.
9. **Upload the site.** On `main` only, it uploads `dist/management` for GitHub Pages.

The `deploy` job runs on `main` only, after the `build` job succeeds. It publishes the uploaded site with `actions/deploy-pages`, and the run page shows the address of the site.

## Environment variables of the build

The `.env` file is not in git, so the workflow sets the variables of the build itself.

| Variable | Value in the workflow | Purpose |
|----------|-----------------------|---------|
| `SITE_PORT` | `4321` | Required by `astro.config.mjs`, although the build serves nothing |
| `SITE_BASE` | The path from Configure Pages, followed by `/`, set in step 2 | The path the site is served under |

## The base path (`SITE_BASE`)

A GitHub Pages site of a repository is served under the name of the repository, as in `lmthelex.github.io/ACCESS-Arequipa/`, and not at the root of its domain. Every link of the site must start with that path, called the base path. Astro adds it to the links it generates through its `base` option.

`astro.config.mjs` reads the base path from the `SITE_BASE` variable of the `.env` file, like `SITE_PORT`. The rules of `SITE_BASE` are these:

1. It is required, and `.env.example` sets it to `/`, so the dev server, the preview server and local builds serve the site at the root.
2. It must start and end with `/`, as in `/` or `/ACCESS-Arequipa/`. If it is missing or does not, the dev server and the build stop with an error.
3. A `SITE_BASE` set in the shell takes precedence over the one in `.env`. The workflow has no `.env` file and sets it from the output of Configure Pages, which is `/ACCESS-Arequipa` for this repository. If the site moves to a custom domain, that output becomes empty, and the base path becomes `/` without any change to the code.
4. Links in the code never start with a bare `/`. They go through `withBase()` or `tabHref()` from `src/lib/navigation.ts`, as the tab links and the favicon do, so they work under any base path.
5. The layout check reads `SITE_BASE` too, and serves and visits the build under the same path. The check in the workflow therefore tests the same build that is deployed.

To build and check the site under the base path of GitHub Pages on your machine, run this from `sites/management`.

```bash
SITE_BASE=/ACCESS-Arequipa/ bun run check:layout
```

The value on the command line applies to that command only. The build in `dist/management` then has the base path in every link. Run `bun run build` again, which takes `/` from `.env`, before you preview the site locally.

## Settings on GitHub

GitHub Pages needs one setting in the repository. In Settings, under Pages, the source is GitHub Actions. With it, GitHub creates the `github-pages` environment that the `deploy` job uses.

The workflow asks for three permissions: reading the repository, writing to Pages, and an identity token that proves to Pages that the deployment comes from this repository.

## Known risks

1. The actions in the workflow are pinned to major versions, such as `actions/deploy-pages@v4`. GitHub occasionally retires old major versions, and the workflow must then move to the newer ones.
2. The workflow installs Node 24 and Bun 1.4.5 by version. When the project changes either version, the workflow must change with it.
3. A link written with a bare `/` works locally but breaks on GitHub Pages. The layout check in the workflow runs under the base path. It fails when a style, script, image or font of a page does not load, and when a link of a page leads to a page or an element that does not exist, so it catches such a link before the deployment. It cannot catch a broken favicon, because the browser of the check never loads the favicon.
