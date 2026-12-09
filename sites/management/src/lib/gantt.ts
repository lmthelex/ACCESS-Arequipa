/**
 * Rows and measures of the Gantt chart in the Schedule tab, shared by the
 * page, which draws the row labels, and the Gantt island, which draws the
 * chart, so their rows line up.
 */
import { confidenceLabels } from "./confidence";
import type { Branch, ObjectiveView, WorkPackageView } from "./data";
import { daysBetween, todayUtc } from "./dates";

/**
 * In CSS pixels at the default font size of 16 px. The chart and the labels
 * convert them to rem, so both follow the font size the reader sets.
 */
export const ganttMeasure = {
	rowHeight: 32,
	/** The month row and the week row above the bars. */
	axisHeight: 48,
	dayWidth: 8,
	/** The font size of the text in the chart, the small size of the tokens. */
	fontSize: 14,
} as const;

/** Converts a measure in pixels at 16 px per rem into a CSS length in rem. */
export function rem(pixels: number): string {
	return `${pixels / 16}rem`;
}

export const branchLabels: Record<Branch, string> = {
	research: "Research",
	engineering: "Engineering",
};

/** A heading row that opens a branch, and the section title the contents link to. */
export interface GanttBranchRow {
	kind: "branch";
	id: Branch;
	label: string;
}

export interface GanttObjectiveRow {
	kind: "objective";
	id: string;
	branch: Branch;
	/** Names the parent of the objective, such as "Answers RQ1". */
	parentLabel: string;
	/** The span of all the work packages of the objective, if it has any. */
	startDay: number | undefined;
	endDay: number | undefined;
}

export interface GanttPackageRow {
	kind: "package";
	id: string;
	branch: Branch;
	startDay: number;
	/** The day after the package ends. */
	endDay: number;
	startLabel: string;
	endLabel: string;
	workingDays: number;
	package: string;
	confidence: string;
	depends_on: string[];
	dependencies: string;
}

export type GanttRow = GanttBranchRow | GanttObjectiveRow | GanttPackageRow;

/** The dependency line of a work package, such as "Depends on WP-R1.1.1". */
export function dependenciesText(workPackage: WorkPackageView): string {
	return workPackage.depends_on.length > 0
		? `Depends on ${workPackage.depends_on.join(", ")}`
		: "No dependencies";
}

/** Names the parent of an objective, such as "Answers RQ1" or "Serves GO". */
export function objectiveParentLabel(objective: ObjectiveView): string {
	const verb = objective.branch === "research" ? "Answers" : "Serves";
	return `${verb} ${objective.parent.id}`;
}

function objectiveRow(objective: ObjectiveView): GanttObjectiveRow {
	const packages = objective.workPackages;
	return {
		kind: "objective",
		id: objective.id,
		branch: objective.branch,
		parentLabel: objectiveParentLabel(objective),
		startDay:
			packages.length > 0
				? Math.min(...packages.map((entry) => entry.startDay))
				: undefined,
		endDay:
			packages.length > 0
				? Math.max(...packages.map((entry) => entry.endDay))
				: undefined,
	};
}

function packageRow(workPackage: WorkPackageView): GanttPackageRow {
	return {
		kind: "package",
		id: workPackage.id,
		branch: workPackage.branch,
		startDay: workPackage.startDay,
		endDay: workPackage.endDay,
		startLabel: workPackage.startLabel,
		endLabel: workPackage.endLabel,
		workingDays: workPackage.workingDays,
		package: workPackage.package,
		confidence: confidenceLabels[workPackage.color],
		depends_on: workPackage.depends_on,
		dependencies: dependenciesText(workPackage),
	};
}

/**
 * Every row of the chart: a heading row per branch, research first, then
 * each objective followed by its work packages, in the order of the data.
 */
export function ganttRows(
	researchObjectives: readonly ObjectiveView[],
	engineeringObjectives: readonly ObjectiveView[],
): GanttRow[] {
	const branch = (
		id: Branch,
		objectives: readonly ObjectiveView[],
	): GanttRow[] => [
		{ kind: "branch", id, label: branchLabels[id] },
		...objectives.flatMap((objective) => [
			objectiveRow(objective),
			...objective.workPackages.map(packageRow),
		]),
	];
	return [
		...branch("research", researchObjectives),
		...branch("engineering", engineeringObjectives),
	];
}

/** Days from the start of the timeline to today, or undefined when today is outside it. */
export function todayOffset(
	startMs: number,
	days: number,
	now: Date,
): number | undefined {
	const offset = daysBetween(new Date(startMs), todayUtc(now));
	return offset >= 0 && offset < days ? offset : undefined;
}

/**
 * The scroll position that centres a bar in a frame, kept within the range
 * the frame can scroll. All values are in the same unit.
 */
export function centredScrollLeft(
	barStart: number,
	barEnd: number,
	frameWidth: number,
	contentWidth: number,
): number {
	const centre = (barStart + barEnd) / 2;
	const wanted = centre - frameWidth / 2;
	return Math.min(Math.max(0, wanted), Math.max(0, contentWidth - frameWidth));
}
