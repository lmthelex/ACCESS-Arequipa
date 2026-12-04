# Installation of the slides sites

This guide explains how to install the tools for the management slides site, run the site on your machine, and check the data. A Linux environment is expected.

## Install Bun

Run the official install script.

```bash
curl -fsSL https://bun.com/install | bash
```

Bun installs into `~/.bun/bin`. Reload your shell config so the new `PATH` takes effect. Use `source ~/.zshrc` for zsh or `source ~/.bashrc` for bash. Opening a new terminal also works.

Check that Bun runs.

```bash
bun --version
```

## Install Node

Install Node 24, the LTS line named Krypton. On Arch Linux it comes in the package `nodejs-lts-krypton`.

```bash
sudo pacman -S nodejs-lts-krypton
node --version
```

## Install the packages

Run every command in this guide from `slides/management`. Install the packages with the frozen lockfile flag.

```bash
bun install --frozen-lockfile
```

This installs exactly the versions recorded in `bun.lock`, so everyone gets the same versions. The install fails if `package.json` no longer matches `bun.lock`, instead of changing the lockfile without notice.

To add a package on purpose, use `bun add`. It updates both `package.json` and `bun.lock`, and both files are committed together.

```bash
bun add <package>
```

## Set the environment variables

The site reads its settings from the `.env` file at the root of the repository. Git ignores `.env`, so create it from the committed `.env.example`, from the repository root.

```bash
cp .env.example .env
```

The file sets two variables.

```dotenv
SLIDE_PORT=4321
SLIDE_RESOLUTION=1920x1080
```

`slides/management/astro.config.mjs` reads this file with Vite's `loadEnv()` helper, pointed at the repository root.

`SLIDE_PORT` is the port of the dev server and the preview server. The config passes it to Astro's `server.port` option, which both `astro dev` and `astro preview` use. If `SLIDE_PORT` is missing or is not a valid port, the dev server and the build stop with an error. If the port is already in use, Astro tries the next free port and prints the one it chose.

`SLIDE_RESOLUTION` is the size of the slide canvas in pixels, written as `<width>x<height>`. It must have a 16 by 9 aspect ratio. If it is missing or invalid, the dev server and the build stop with an error.

## Run the dev server

Start the dev server.

```bash
bun run dev
```

Then open `localhost:{SLIDE_PORT}` in your browser. Editing a YAML file in `data/management` reloads the page, so the slides always show the current data. A change to a Zod schema in `src/lib/schemas.ts` needs a restart of the dev server.

## Build and preview

Build the static site. The output goes to `dist/management` at the root of the repository, which git ignores.

```bash
bun run build
```

Serve the built site to check it before sharing.

```bash
bun run preview
```

## Check the data and the code

Run the data validation after you edit any YAML file in `data/management`. It runs `scripts/validate.ts`, which applies the rules in [data_files.md](data_files.md#validation-rules).

```bash
bun run validate
```

Run the full check before every commit. It runs type checking (`astro check`), Biome, the data validation and the tests (`bun test`). It must pass before you commit.

```bash
bun run check
```
