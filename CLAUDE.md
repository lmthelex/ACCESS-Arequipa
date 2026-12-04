# Instructions for Claude

## Slides dev server

Start the dev server of a slides site in background mode, from its folder (for example `slides/management`).

```bash
bun run dev --background
```

Manage the background server with these commands.

```bash
bun astro dev status
bun astro dev logs
bun astro dev stop
```

Always stop the server when you are done. Bun lives in `~/.bun/bin`, which may be missing from the `PATH` of a non-interactive shell. Call `~/.bun/bin/bun` in that case.
