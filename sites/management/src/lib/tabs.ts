/** The four tabs of the deck, in navigation order. Their labels are fixed text. */
export const tabs = [
	{ id: "generalities", label: "Generalities", path: "" },
	{ id: "wbs", label: "WBS", path: "wbs/" },
	{ id: "traceability", label: "Traceability", path: "traceability/" },
	{ id: "schedule", label: "Schedule", path: "schedule/" },
] as const;

export type TabId = (typeof tabs)[number]["id"];

/** A path of the site, under its base path, which is not / on GitHub Pages. */
export function withBase(path: string): string {
	return `${import.meta.env.BASE_URL.replace(/\/?$/, "/")}${path}`;
}

/** The URL of a tab, under the base path of the site. */
export function tabHref(path: string): string {
	return withBase(path);
}

/** The tabs before and after the given one, for continuous navigation. */
export function neighbours(id: TabId): {
	previous: string | undefined;
	next: string | undefined;
} {
	const index = tabs.findIndex((tab) => tab.id === id);
	const previous = tabs[index - 1];
	const next = tabs[index + 1];
	return {
		previous: previous ? tabHref(previous.path) : undefined,
		next: next ? tabHref(next.path) : undefined,
	};
}
