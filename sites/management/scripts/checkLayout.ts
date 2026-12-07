/**
 * Checks the layout of the built site in a real browser. It serves
 * dist/management, visits every slide of every tab at three window sizes and
 * fails when the page scrolls, when an element leaves its slide or the
 * content area of the slide, or when text is smaller than the small size of
 * 9.8 pt. Only the Gantt panel of the Schedule tab may hold content beyond
 * its frame, since it scrolls. A screenshot of every slide goes to
 * dist/layout at the root of the repository.
 *
 * Run it with `bun run check:layout`, which builds the site first.
 */
import { mkdir } from "node:fs/promises";
import { join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { loadEnv } from "vite";
import { tabs } from "../src/lib/tabs";

const distFolder = fileURLToPath(
	new URL("../../../dist/management/", import.meta.url),
);
const screenshotFolder = fileURLToPath(
	new URL("../../../dist/layout/", import.meta.url),
);
// The base path of the build, read like astro.config.mjs reads it.
const sitePath =
	loadEnv(
		"production",
		fileURLToPath(new URL("../../../", import.meta.url)),
		"",
	).SITE_BASE || "/";
const viewports = [
	{ width: 1920, height: 1080 },
	{ width: 1366, height: 768 },
	{ width: 1280, height: 720 },
];

/** Serves the built site on a free port, so it never clashes with the dev server. */
const server = Bun.serve({
	port: 0,
	async fetch(request) {
		const url = new URL(request.url).pathname;
		if (!url.startsWith(sitePath)) {
			return new Response("Not found", { status: 404 });
		}
		const path = normalize(
			decodeURIComponent(`/${url.slice(sitePath.length)}`),
		);
		const candidates = path.endsWith("/")
			? [join(distFolder, path, "index.html")]
			: [join(distFolder, path), join(distFolder, path, "index.html")];
		for (const candidate of candidates) {
			const file = Bun.file(candidate);
			if (candidate.startsWith(distFolder) && (await file.exists())) {
				return new Response(file);
			}
		}
		return new Response("Not found", { status: 404 });
	},
});

if (!(await Bun.file(join(distFolder, "index.html")).exists())) {
	console.error("dist/management has no build. Run `bun run build` first.");
	process.exit(1);
}

/** Runs in the page and lists the layout problems of the visible slide. */
function findProblems(): string[] {
	const problems: string[] = [];
	const root = document.documentElement;
	if (
		root.scrollWidth > window.innerWidth ||
		root.scrollHeight > window.innerHeight
	) {
		problems.push("the page scrolls");
	}

	const deck = document.getElementById("deck");
	const slide = document.querySelector("[data-slide]:not([hidden])");
	const content = slide?.querySelector("[data-slide-content]");
	if (!deck || !slide || !content) return ["the slide frame is missing"];

	const scale = deck.getBoundingClientRect().width / deck.offsetWidth;
	const pointInPixels = deck.offsetWidth / 720;
	const smallest = 9.8 * pointInPixels;
	const slideBox = slide.getBoundingClientRect();
	const contentBox = content.getBoundingClientRect();
	const tolerance = 1;

	const describe = (element: Element): string => {
		const text = element.textContent?.trim().replace(/\s+/g, " ") ?? "";
		const label = text.length > 40 ? `${text.slice(0, 40)}...` : text;
		return `<${element.tagName.toLowerCase()}> "${label}"`;
	};
	const isInside = (box: DOMRect, frame: DOMRect): boolean =>
		box.left >= frame.left - tolerance &&
		box.right <= frame.right + tolerance &&
		box.top >= frame.top - tolerance &&
		box.bottom <= frame.bottom + tolerance;

	for (const element of slide.querySelectorAll("*")) {
		const box = element.getBoundingClientRect();
		if (box.width === 0 && box.height === 0) continue;

		const panel = element.closest("[data-scroll-panel]");
		const scrollsInPanel = panel !== null && panel !== element;
		if (!scrollsInPanel) {
			const inContent = content.contains(element) && element !== content;
			if (!isInside(box, inContent ? contentBox : slideBox)) {
				problems.push(
					`${describe(element)} leaves the ${inContent ? "content area" : "slide"}`,
				);
			}
		}

		const hasText = Array.from(element.childNodes).some(
			(node) => node.nodeType === Node.TEXT_NODE && node.textContent?.trim(),
		);
		if (hasText) {
			const fontSize = Number.parseFloat(getComputedStyle(element).fontSize);
			// SVG text is scaled by its viewBox, so its size on the canvas comes from the transform.
			const size =
				element instanceof SVGGraphicsElement
					? (fontSize * (element.getScreenCTM()?.a ?? scale)) / scale
					: fontSize;
			if (size < smallest - 0.05) {
				problems.push(
					`${describe(element)} has text of ${(size / pointInPixels).toFixed(1)} pt`,
				);
			}
		}
	}

	if (
		content.scrollHeight > content.clientHeight + tolerance ||
		content.scrollWidth > content.clientWidth + tolerance
	) {
		problems.push("the content overflows the content area");
	}
	return problems;
}

const browser = await chromium.launch();
const base = `http://localhost:${server.port}${sitePath}`;
let failures = 0;
let slideCount = 0;

try {
	for (const viewport of viewports) {
		const size = `${viewport.width}x${viewport.height}`;
		await mkdir(join(screenshotFolder, size), { recursive: true });
		const page = await browser.newPage({ viewport });
		const errors: string[] = [];
		page.on("pageerror", (error) => errors.push(String(error)));
		// A file that does not load, such as a link without the base path, is a failure too.
		page.on("response", (response) => {
			if (response.status() >= 400) {
				errors.push(`${response.status()} ${response.url()}`);
			}
		});

		for (const tab of tabs) {
			await page.goto(`${base}${tab.path}#1`, { waitUntil: "networkidle" });
			await page.evaluate(() => document.fonts.ready);
			const total = await page.locator("[data-slide]").count();
			for (let index = 1; index <= total; index += 1) {
				await page.evaluate((slide) => {
					window.location.hash = `#${slide}`;
				}, index);
				await page.waitForFunction(
					(slide) =>
						document.querySelectorAll<HTMLElement>("[data-slide]")[slide - 1]
							?.hidden === false,
					index,
				);
				const problems = await page.evaluate(findProblems);
				await page.screenshot({
					path: join(screenshotFolder, size, `${tab.id}-${index}.png`),
				});
				slideCount += 1;
				for (const problem of problems) {
					failures += 1;
					console.error(`${size}, ${tab.label} ${index}/${total}, ${problem}`);
				}
			}
		}
		for (const error of errors) {
			failures += 1;
			console.error(`${size}, page error, ${error}`);
		}
		await page.close();
	}
} finally {
	await browser.close();
	server.stop(true);
}

if (failures > 0) {
	console.error(`\n${failures} layout problem(s).`);
	process.exit(1);
}
console.log(
	`${slideCount} slides at ${viewports.length} window sizes pass the layout check. Screenshots are in dist/layout.`,
);
