/**
 * Checks the built site in a real browser. It serves dist/management and
 * visits every page at five window sizes, one per breakpoint of the 2x Grid.
 * It fails when:
 *
 * 1. the page scrolls horizontally, or an element passes the edge of the
 *    window, except inside the timeline of the Schedule tab and the scroll
 *    bar above it, the only elements of the site that may scroll
 *    horizontally;
 * 2. text is smaller than the small size of the design tokens, 14 px;
 * 3. a file does not load, or a script throws;
 * 4. a link inside the site points at a page or an element that does not
 *    exist;
 * 5. a deep link leaves its target under the sticky bars or out of view;
 * 6. the Schedule tab does not centre the bar of the work package in the URL;
 * 7. the left panel does not start expanded at lg and above, does not keep
 *    its state from one page to the next, or its overlay below lg does not
 *    open and close;
 * 8. in the Schedule tab, the package rows differ in height, a bar is not
 *    centred on the row of its label, or the scroll bar above the timeline
 *    and the timeline do not scroll together.
 *
 * A full-page screenshot of every page goes to dist/layout at the root of
 * the repository. Run it with `bun run check:layout`, which builds the site
 * first.
 */
import { mkdir, rm } from "node:fs/promises";
import { join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, type Page } from "playwright";
import { loadEnv } from "vite";
import { tabs } from "../src/lib/navigation";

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
	).SITE_BASE ?? "";
if (!sitePath.startsWith("/") || !sitePath.endsWith("/")) {
	console.error(
		"SITE_BASE is missing or invalid. Copy .env.example to .env at the repository root.",
	);
	process.exit(1);
}

const viewports = [
	{ name: "sm", width: 360, height: 740 },
	{ name: "md", width: 768, height: 1024 },
	{ name: "lg", width: 1056, height: 800 },
	{ name: "xlg", width: 1366, height: 768 },
	{ name: "max", width: 1920, height: 1080 },
] as const;
const pages = [
	{ name: "welcome", path: "" },
	...tabs.map((tab) => ({ name: tab.id, path: tab.path })),
];
/** The small size of the design tokens, 0.875 rem. */
const smallestText = 14;
/** Deep links whose target must land in view, below the sticky bars. */
const deepLinks = [
	"management/generalities/#EO4",
	"management/wbs/#RO2.3",
	"management/wbs/#WP-R2.2.3",
	"management/schedule/#WP-R2.2.2",
];
/** The work package the Schedule check centres, a bar in the middle of the timeline. */
const centredPackage = "WP-R2.2.2";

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

const base = `http://localhost:${server.port}${sitePath}`;
const failures: string[] = [];
const fail = (where: string, problem: string): void => {
	failures.push(`${where}, ${problem}`);
};

/** Runs in the page and lists the elements that break checks 1 and 2. */
function findLayoutProblems(smallest: number): string[] {
	const problems: string[] = [];
	const root = document.documentElement;
	if (root.scrollWidth > window.innerWidth + 1) {
		problems.push(
			`the page scrolls horizontally by ${root.scrollWidth - window.innerWidth} px`,
		);
	}
	const describe = (element: Element): string => {
		const text = element.textContent?.trim().replace(/\s+/g, " ") ?? "";
		const label = text.length > 40 ? `${text.slice(0, 40)}...` : text;
		return `<${element.tagName.toLowerCase()}> "${label}"`;
	};
	/**
	 * The part of the box that an ancestor with hidden or clipped overflow
	 * lets show, such as the indicator of a progress bar at 0 %.
	 */
	const visibleBox = (element: Element): DOMRect => {
		const box = element.getBoundingClientRect();
		let left = box.left;
		let right = box.right;
		for (
			let ancestor = element.parentElement;
			ancestor !== null;
			ancestor = ancestor.parentElement
		) {
			const overflow = getComputedStyle(ancestor).overflowX;
			if (overflow !== "hidden" && overflow !== "clip") continue;
			const clip = ancestor.getBoundingClientRect();
			left = Math.max(left, clip.left);
			right = Math.min(right, clip.right);
		}
		return new DOMRect(left, box.top, Math.max(0, right - left), box.height);
	};
	for (const element of document.body.querySelectorAll("*")) {
		if (element.closest("dialog:not([open])")) continue;
		const style = getComputedStyle(element);
		if (style.display === "none" || style.visibility === "hidden") continue;
		const box = visibleBox(element);
		// Empty boxes and visually hidden text, which is clipped to 1 px.
		if (box.width <= 1 && box.height <= 1) continue;

		const frame = element.closest("[data-scroll-frame]");
		const scrollsInFrame = frame !== null && frame !== element;
		if (
			!scrollsInFrame &&
			(box.left < -1 || box.right > window.innerWidth + 1)
		) {
			problems.push(`${describe(element)} passes the edge of the window`);
		}

		const hasText = Array.from(element.childNodes).some(
			(node) => node.nodeType === Node.TEXT_NODE && node.textContent?.trim(),
		);
		if (hasText) {
			const fontSize = Number.parseFloat(style.fontSize);
			// SVG text is scaled by its viewBox, so its size comes from the transform.
			const size =
				element instanceof SVGGraphicsElement
					? fontSize * (element.getScreenCTM()?.a ?? 1)
					: fontSize;
			if (size < smallest - 0.05) {
				problems.push(`${describe(element)} has text of ${size.toFixed(1)} px`);
			}
		}
	}
	return problems;
}

/** Runs in the page and lists the links inside the site, with their fragment. */
function siteLinks(): string[] {
	return Array.from(document.querySelectorAll("a[href]"))
		.map((link) => new URL(link.getAttribute("href") ?? "", location.href))
		.filter((url) => url.origin === location.origin)
		.map((url) => url.href);
}

/** Checks 4: every link inside the site reaches an existing page and element. */
async function checkLinks(links: Set<string>): Promise<void> {
	const pagesByPath = new Map<string, string | undefined>();
	for (const link of links) {
		const url = new URL(link);
		if (!pagesByPath.has(url.pathname)) {
			const response = await fetch(`${url.origin}${url.pathname}`);
			pagesByPath.set(
				url.pathname,
				response.ok ? await response.text() : undefined,
			);
		}
		const html = pagesByPath.get(url.pathname);
		if (html === undefined) {
			fail("links", `${url.pathname} does not exist`);
			continue;
		}
		const id = decodeURIComponent(url.hash.slice(1));
		if (id !== "" && !html.includes(`id="${id}"`)) {
			fail("links", `${url.pathname} has no element with the id ${id}`);
		}
	}
}

/** The bottom of the sticky bars, in pixels from the top of the window. */
async function stickyBottom(page: Page): Promise<number> {
	return page.evaluate(() => {
		const bars = [
			document.querySelector("header"),
			document.querySelector('[data-toc="bar"]'),
		];
		return Math.max(
			0,
			...bars
				.filter(
					(bar): bar is HTMLElement =>
						bar instanceof HTMLElement &&
						getComputedStyle(bar).display !== "none",
				)
				.map((bar) => bar.getBoundingClientRect().bottom),
		);
	});
}

/** Checks 5 and 6 at one window size. */
async function checkDeepLinks(page: Page, size: string): Promise<void> {
	for (const link of deepLinks) {
		await page.goto(`${base}${link}`, { waitUntil: "networkidle" });
		await page.evaluate(() => document.fonts.ready);
		const id = decodeURIComponent(link.split("#")[1] ?? "");
		if (link.includes("schedule/")) {
			await page.waitForSelector("astro-island:not([ssr])");
		}
		const bottom = await stickyBottom(page);
		const target = await page.evaluate((targetId) => {
			const element = document.getElementById(targetId);
			if (element === null) return undefined;
			const box = element.getBoundingClientRect();
			return {
				top: box.top,
				isTarget: element.matches(":target"),
			};
		}, id);
		const where = `${size}, ${link}`;
		if (target === undefined) {
			fail(where, "the target does not exist");
			continue;
		}
		if (target.top < bottom - 1) {
			fail(where, `the target is under the sticky bars (${target.top} px)`);
		}
		const viewport = page.viewportSize();
		if (viewport && target.top > viewport.height - 20) {
			fail(where, `the target is out of view (${target.top} px)`);
		}
		if (!target.isTarget) fail(where, "the target is not highlighted");
	}

	await page.goto(`${base}management/schedule/#${centredPackage}`, {
		waitUntil: "networkidle",
	});
	await page.waitForSelector("astro-island:not([ssr])");
	const centring = await page.evaluate((id) => {
		const frame = document.querySelector<HTMLElement>("[data-gantt-frame]");
		const bar = frame?.querySelector(`a[href$="#${id}"]`);
		if (!frame || !bar) return undefined;
		const frameBox = frame.getBoundingClientRect();
		const barBox = bar.getBoundingClientRect();
		const atLimit =
			frame.scrollLeft <= 0 ||
			frame.scrollLeft >= frame.scrollWidth - frame.clientWidth - 1;
		return {
			offset:
				barBox.left + barBox.width / 2 - (frameBox.left + frameBox.width / 2),
			atLimit,
			inView: barBox.left >= frameBox.left && barBox.right <= frameBox.right,
		};
	}, centredPackage);
	const where = `${size}, schedule #${centredPackage}`;
	if (centring === undefined) {
		fail(where, "the bar or the timeline frame is missing");
	} else if (
		Math.abs(centring.offset) > 2 &&
		!(centring.atLimit && centring.inView)
	) {
		fail(where, `the bar is ${centring.offset.toFixed(0)} px off centre`);
	}
}

/** Checks 7. */
async function checkPanel(page: Page, size: string, wide: boolean) {
	const state = () =>
		page.evaluate(
			() =>
				document.querySelector<HTMLElement>('[data-slot="sidebar-provider"]')
					?.dataset.state,
		);
	await page.goto(`${base}management/generalities/`, {
		waitUntil: "networkidle",
	});
	await page.evaluate(() => localStorage.removeItem("access-panel"));
	await page.reload({ waitUntil: "networkidle" });
	const toggle = page.locator("[data-panel-toggle]");
	if (wide) {
		if ((await state()) !== "expanded") {
			fail(`${size}, panel`, "the panel does not start expanded");
		}
		await toggle.click();
		await page.goto(`${base}management/wbs/`, { waitUntil: "networkidle" });
		const sidebar = await page.evaluate(
			() =>
				document.querySelector<HTMLElement>('[data-slot="sidebar"]')?.dataset
					.collapsible,
		);
		if ((await state()) !== "collapsed" || sidebar !== "icon") {
			fail(`${size}, panel`, "the collapsed state does not persist");
		}
		await toggle.click();
		await page.goto(`${base}management/schedule/`, {
			waitUntil: "networkidle",
		});
		if ((await state()) !== "expanded") {
			fail(`${size}, panel`, "the expanded state does not persist");
		}
	} else {
		const overlay = page.locator('[data-slot="sidebar-mobile"] dialog');
		await toggle.click();
		await overlay.waitFor({ state: "visible" });
		if ((await toggle.getAttribute("aria-expanded")) !== "true") {
			fail(`${size}, panel`, "the toggle does not report the open overlay");
		}
		await page.keyboard.press("Escape");
		await overlay.waitFor({ state: "hidden" });
	}
	await page.evaluate(() => localStorage.removeItem("access-panel"));
}

/** Waits until the islands have run and the layout has settled. */
async function settle(page: Page): Promise<void> {
	await page.evaluate(() => document.fonts.ready);
	await page.waitForFunction(
		() => document.querySelector("astro-island[ssr]") === null,
	);
	await page.evaluate(
		() =>
			new Promise((resolve) =>
				requestAnimationFrame(() => requestAnimationFrame(resolve)),
			),
	);
}

/** Checks 8. */
async function checkSchedule(page: Page, size: string): Promise<void> {
	await page.goto(`${base}management/schedule/`, { waitUntil: "networkidle" });
	await settle(page);
	const where = `${size}, schedule`;
	const rows = await page.evaluate(() => {
		const labels = document.querySelector("[data-gantt-labels]");
		const frame = document.querySelector("[data-gantt-frame]");
		const packages = Array.from(
			document.querySelectorAll<HTMLElement>('[data-gantt-row="package"]'),
		);
		return {
			measured: labels?.hasAttribute("data-measured") ?? false,
			heights: packages.map((row) => row.getBoundingClientRect().height),
			offsets: packages.map((row) => {
				const box = row.getBoundingClientRect();
				const bar = frame
					?.querySelector(`a[href$="#${row.id}"] rect`)
					?.getBoundingClientRect();
				return bar === undefined
					? Number.NaN
					: bar.top + bar.height / 2 - (box.top + box.height / 2);
			}),
		};
	});
	if (!rows.measured) fail(where, "the island did not measure the labels");
	if (Math.max(...rows.heights) - Math.min(...rows.heights) > 0.5) {
		fail(where, "the package rows differ in height");
	}
	const offset = Math.max(...rows.offsets.map(Math.abs));
	if (!(offset <= 1)) {
		fail(where, `a bar is ${offset.toFixed(1)} px off the centre of its row`);
	}
	const scrolled = await page.evaluate(async () => {
		const top = document.querySelector<HTMLElement>("[data-gantt-top-scroll]");
		const frame = document.querySelector<HTMLElement>("[data-gantt-frame]");
		if (!top || !frame) return undefined;
		const frameRequest = () =>
			new Promise((resolve) =>
				requestAnimationFrame(() => requestAnimationFrame(resolve)),
			);
		const sameWidth = Math.abs(top.scrollWidth - frame.scrollWidth) <= 1;
		top.scrollLeft = 40;
		await frameRequest();
		const followsTop = Math.abs(frame.scrollLeft - top.scrollLeft) <= 1;
		frame.scrollLeft = 120;
		await frameRequest();
		const followsFrame = Math.abs(frame.scrollLeft - top.scrollLeft) <= 1;
		return { sameWidth, followsTop, followsFrame };
	});
	if (scrolled === undefined) {
		fail(where, "the scroll bar above the timeline is missing");
	} else {
		if (!scrolled.sameWidth) {
			fail(where, "the scroll bar above the timeline has another width");
		}
		if (!scrolled.followsTop || !scrolled.followsFrame) {
			fail(where, "the two scroll bars of the timeline do not move together");
		}
	}
}

// Screenshots of an earlier run would mix with the new ones.
await rm(screenshotFolder, { recursive: true, force: true });
const browser = await chromium.launch();
let pageCount = 0;

try {
	for (const viewport of viewports) {
		const size = `${viewport.name} ${viewport.width}x${viewport.height}`;
		const folder = join(screenshotFolder, viewport.name);
		await mkdir(folder, { recursive: true });
		// Reduced motion turns off smooth scrolling, so positions settle at once.
		const context = await browser.newContext({
			viewport: { width: viewport.width, height: viewport.height },
			reducedMotion: "reduce",
		});
		const page = await context.newPage();
		const errors: string[] = [];
		page.on("pageerror", (error) => errors.push(String(error)));
		// A file that does not load, such as a link without the base path, is a failure too.
		page.on("response", (response) => {
			if (response.status() >= 400) {
				errors.push(`${response.status()} ${response.url()}`);
			}
		});

		const links = new Set<string>();
		for (const entry of pages) {
			await page.goto(`${base}${entry.path}`, { waitUntil: "networkidle" });
			await settle(page);
			for (const problem of await page.evaluate(
				findLayoutProblems,
				smallestText,
			)) {
				fail(`${size}, ${entry.name}`, problem);
			}
			for (const link of await page.evaluate(siteLinks)) links.add(link);
			await page.screenshot({
				path: join(folder, `${entry.name}.png`),
				fullPage: true,
			});
			pageCount += 1;
		}
		if (viewport.name === "sm") await checkLinks(links);
		await checkDeepLinks(page, size);
		await checkSchedule(page, size);
		await checkPanel(page, size, viewport.width >= 1056);

		for (const error of errors) fail(size, `page error, ${error}`);
		await context.close();
	}
} finally {
	await browser.close();
	server.stop(true);
}

if (failures.length > 0) {
	console.error(failures.join("\n"));
	console.error(`\n${failures.length} layout problem(s).`);
	process.exit(1);
}
console.log(
	`${pages.length} pages at ${viewports.length} window sizes pass the layout check, ${pageCount} screenshots in dist/layout.`,
);
