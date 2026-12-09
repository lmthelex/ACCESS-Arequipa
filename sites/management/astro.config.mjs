// @ts-check
import { fileURLToPath } from "node:url";
import react from "@astrojs/react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";
import { loadEnv } from "vite";

// Node 24 (Krypton) is the only supported runtime, see docs/sites/tech_stack.md.
const nodeMajor = Number(process.versions.node.split(".")[0]);
if (nodeMajor !== 24) {
	throw new Error(
		`Node 24 (Krypton) is required, but Node ${process.versions.node} is running.`,
	);
}

// The port and the base path live in the .env file at the repository root. A
// variable set in the shell, as the deploy workflow sets SITE_BASE, takes
// precedence over the file.
const repoRoot = fileURLToPath(new URL("../..", import.meta.url));
const env = loadEnv(process.env.NODE_ENV ?? "development", repoRoot, "");
const port = Number(env.SITE_PORT);
if (!Number.isInteger(port) || port <= 0) {
	throw new Error(
		"SITE_PORT is missing or invalid. Copy .env.example to .env at the repository root.",
	);
}

// The path the site is served under: / on a local machine, and on GitHub Pages
// the path of the repository, such as /ACCESS-Arequipa/, set by the workflow.
const base = env.SITE_BASE ?? "";
if (!base.startsWith("/") || !base.endsWith("/")) {
	throw new Error(
		"SITE_BASE is missing or invalid. It must start and end with /, such as / or /ACCESS-Arequipa/. Copy .env.example to .env at the repository root.",
	);
}

// https://astro.build/config
export default defineConfig({
	base,
	outDir: fileURLToPath(new URL("../../dist/management", import.meta.url)),
	server: { port },
	// The dev toolbar would cover the bottom of the pages.
	devToolbar: { enabled: false },
	integrations: [react()],
	vite: {
		plugins: [tailwindcss()],
	},
});
