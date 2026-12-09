# Installation of the sites

This guide explains how to install the tools for the management site and set its environment variables. The commands to run, build and test the site are in [tech_stack.md](tech_stack.md#commands).

## Installation of dependencies on Linux

Here are the commands to install all the dependencies to run the site. A Linux environment is expected.

### Install Bun

Run the official install script.

```bash
curl -fsSL https://bun.com/install | bash
```

Bun installs into `~/.bun/bin`. Reload your shell config so the new `PATH` takes effect. Use `source ~/.zshrc` for zsh or `source ~/.bashrc` for bash. Opening a new terminal also works.

Check that Bun runs.

```bash
bun --version
```

### Install Node

Install Node 24, the LTS line named Krypton. On Arch Linux it comes in the package `nodejs-lts-krypton`.

```bash
sudo pacman -S nodejs-lts-krypton
node --version
```

### Install uv

uv runs the commands of the site from the root of the repository. Run the official install script.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version
```

### Install the packages

Run every command in this guide from `sites/management`. Install the packages with the frozen lockfile flag.

```bash
bun install --frozen-lockfile
```

This installs exactly the versions recorded in `bun.lock`, so everyone gets the same versions. The install fails if `package.json` does not match `bun.lock`, instead of changing the lockfile without notice.

To add a package on purpose, use `bun add`. It updates both `package.json` and `bun.lock`, and both files are committed together.

```bash
bun add <package>
```

## Installation of dependencies on Windows

The steps match the Linux ones. They are a guide, and they have not been tested on a Windows machine.

1. Install Bun with the official script, from PowerShell.

   ```powershell
   powershell -c "irm bun.sh/install.ps1 | iex"
   ```

2. Install Node 24 with the installer for the Krypton line from the [Node.js download page](https://nodejs.org/en/download). The newest LTS line may be a later one, and the site only accepts Node 24.
3. Install uv with the official script, from PowerShell.

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

4. Open a new terminal, so the new `PATH` takes effect, and install the packages as in [Install the packages](#install-the-packages).
5. Create the `.env` file as the next section explains, with `copy .env.example .env` instead of `cp`.

## Set the environment variables

The site reads its settings from the `.env` file at the root of the repository. Git ignores `.env`, so create it from the committed `.env.example`, from the repository root.

```bash
cp .env.example .env
```

The file sets two variables.

```dotenv
SITE_PORT=4321
SITE_BASE=/
```

`sites/management/astro.config.mjs` reads this file with Vite's `loadEnv()` helper, pointed at the repository root. A variable set in the shell takes precedence over the same variable in the file.

`SITE_PORT` is the port of the dev server and the preview server. The config passes it to Astro's `server.port` option, which both `astro dev` and `astro preview` use. If `SITE_PORT` is missing or is not a valid port, the dev server and the build stop with an error. If the port is already in use, Astro tries the next free port and prints the one it chose.

`SITE_BASE` is the path the site is served under, which Astro adds to every link through its `base` option. Keep it at `/` on your machine, so the site is served at the root. It must start and end with `/`. If it is missing or invalid, the dev server and the build stop with an error. On GitHub Pages the site is served under the path of the repository, which the deploy workflow sets, as [deploy.md](deploy.md#the-base-path-site_base) explains.
