/**
 * The routes of the site and the links between them. Every link goes through
 * withBase, so the site works under the base path of GitHub Pages.
 */

/**
 * The documentation sections of the site, shown on the welcome page and in
 * the top bar. A section without a path is shown as not available yet. When
 * the software documentation exists, set its path here and nowhere else.
 */
export const docSections = [
	{
		id: "management",
		label: "Management documentation",
		path: "management/",
	},
	{
		id: "software",
		label: "Software documentation",
		path: undefined,
	},
] as const satisfies readonly {
	id: string;
	label: string;
	path: string | undefined;
}[];

export type DocSectionId = (typeof docSections)[number]["id"];

/** The tabs of the management documentation, in the order of the left panel. */
export const tabs = [
	{ id: "methodology", label: "Methodology", path: "management/" },
	{
		id: "generalities",
		label: "Generalities",
		path: "management/generalities/",
	},
	{ id: "wbs", label: "WBS", path: "management/wbs/" },
	{ id: "schedule", label: "Schedule", path: "management/schedule/" },
] as const;

export type TabId = (typeof tabs)[number]["id"];

/** A path of the site, under its base path, which is not / on GitHub Pages. */
export function withBase(path: string): string {
	return `${import.meta.env.BASE_URL.replace(/\/?$/, "/")}${path}`;
}

/** The URL of a tab, optionally at an element of the page, such as WP-R1.2.3. */
export function tabHref(id: TabId, fragment?: string): string {
	const tab = tabs.find((entry) => entry.id === id);
	if (tab === undefined) throw new Error(`Unknown tab ${id}`);
	const hash = fragment === undefined ? "" : `#${encodeURIComponent(fragment)}`;
	return `${withBase(tab.path)}${hash}`;
}

/** The URL of a documentation section, or undefined while it is not available. */
export function docSectionHref(id: DocSectionId): string | undefined {
	const section = docSections.find((entry) => entry.id === id);
	if (section === undefined) throw new Error(`Unknown section ${id}`);
	return section.path === undefined ? undefined : withBase(section.path);
}
