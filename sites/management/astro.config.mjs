// @ts-check
import { fileURLToPath } from "node:url";
import react from "@astrojs/react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";
import { loadEnv } from "vite";

// Node 24 (Krypton) is the only supported runtime, see docs/slides/tech_stack.md.
const nodeMajor = Number(process.versions.node.split(".")[0]);
if (nodeMajor !== 24) {
	throw new Error(
		`Node 24 (Krypton) is required, but Node ${process.versions.node} is running.`,
	);
}

// The port lives in the .env file at the repository root.
const repoRoot = fileURLToPath(new URL("../..", import.meta.url));
const env = loadEnv(process.env.NODE_ENV ?? "development", repoRoot, "");
const port = Number(env.SLIDE_PORT);
if (!Number.isInteger(port) || port <= 0) {
	throw new Error(
		"SLIDE_PORT is missing or invalid. Copy .env.example to .env at the repository root.",
	);
}

// The slide canvas size, as <width>x<height> in pixels, with a 16 by 9 aspect ratio.
const resolution = /^(\d+)x(\d+)$/.exec(env.SLIDE_RESOLUTION ?? "");
const slideWidth = Number(resolution?.[1]);
const slideHeight = Number(resolution?.[2]);
if (!resolution || slideWidth <= 0 || slideWidth * 9 !== slideHeight * 16) {
	throw new Error(
		"SLIDE_RESOLUTION is missing or invalid. Use <width>x<height> with a 16 by 9 aspect ratio, such as 1920x1080.",
	);
}

// The path the site is served under. It is / everywhere except on GitHub Pages,
// where the deploy workflow sets it to the repository path, such as /ACCESS-Arequipa/.
const base = env.SITE_BASE || "/";
if (!base.startsWith("/") || !base.endsWith("/")) {
	throw new Error(
		"SITE_BASE must start and end with /, such as /ACCESS-Arequipa/.",
	);
}

// https://astro.build/config
export default defineConfig({
	base,
	outDir: fileURLToPath(new URL("../../dist/management", import.meta.url)),
	server: { port },
	// The dev toolbar would cover the bottom of the slides.
	devToolbar: { enabled: false },
	integrations: [react()],
	vite: {
		plugins: [tailwindcss()],
		// The canvas size reaches the code only through src/lib/canvas.ts.
		define: {
			"import.meta.env.SLIDE_WIDTH": JSON.stringify(slideWidth),
			"import.meta.env.SLIDE_HEIGHT": JSON.stringify(slideHeight),
		},
	},
});
