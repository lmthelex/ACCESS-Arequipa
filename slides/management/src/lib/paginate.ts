/**
 * Splits content across slides. Heights are estimated in PDF points from the
 * font sizes in src/styles/global.css, and scripts/checkLayout.ts confirms in
 * a real browser that nothing overflows.
 */
import { canvasHeight, pt } from "./canvas";

/** Font sizes in PDF points. They mirror the --text tokens in global.css. */
export const fontPt = {
	subtitle: 14.3,
	label: 12,
	body: 11.3,
	small: 9.8,
} as const;

export const lineHeight = 1.3;

/** Average glyph width of Nunito Sans, as a share of the font size, with a safety margin. */
const glyphWidth = 0.5;

/** The content area of a slide, in PDF points. It mirrors the frame in Slide.astro. */
export const contentArea = {
	top: 92,
	bottom: 12,
	left: 22,
	right: 129,
	width: 720 - 22 - 129,
	get height(): number {
		return canvasHeight / pt - this.top - this.bottom;
	},
} as const;

/** Lines that a text needs at a font size and width, wrapping on whole words. */
export function lineCount(text: string, size: number, widthPt: number): number {
	const perLine = Math.max(1, Math.floor(widthPt / (size * glyphWidth)));
	let lines = 1;
	let used = 0;
	for (const word of text.split(/\s+/).filter(Boolean)) {
		const length = word.length;
		if (used === 0) {
			used = length;
		} else if (used + 1 + length <= perLine) {
			used += 1 + length;
		} else {
			lines += 1;
			used = length;
		}
		while (used > perLine) {
			lines += 1;
			used -= perLine;
		}
	}
	return lines;
}

/** Height of a wrapped text, in PDF points. */
export function textHeight(
	text: string,
	size: number,
	widthPt: number,
): number {
	return lineCount(text, size, widthPt) * size * lineHeight;
}

/**
 * Fills pages in order until the next item would not fit. An item taller
 * than a whole page gets a page of its own. breakBefore forces a new page,
 * for example when a new research question starts.
 */
export function paginate<Item>(
	items: readonly Item[],
	heightOf: (item: Item) => number,
	capacityOf: (page: number) => number,
	breakBefore: (item: Item, previous: Item) => boolean = () => false,
): Item[][] {
	const pages: Item[][] = [];
	let page: Item[] = [];
	let used = 0;
	items.forEach((item, index) => {
		const height = heightOf(item);
		const previous = items[index - 1];
		const forced = previous !== undefined && breakBefore(item, previous);
		if (
			page.length > 0 &&
			(forced || used + height > capacityOf(pages.length))
		) {
			pages.push(page);
			page = [];
			used = 0;
		}
		page.push(item);
		used += height;
	});
	if (page.length > 0) pages.push(page);
	return pages;
}
