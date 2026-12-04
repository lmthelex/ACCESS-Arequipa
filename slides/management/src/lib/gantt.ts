/**
 * Measures and row types of the Gantt chart in the Schedule tab, shared by
 * the page, which draws the labels, and the Gantt island, which draws the
 * chart, so their rows line up.
 */
import type { Branch } from "./data";
import { daysBetween, todayUtc } from "./dates";

/** In PDF points. */
export const ganttMeasure = {
	rowHeight: 18,
	/** The month row and the week row above the bars. */
	axisHeight: 30,
	dayWidth: 6,
	labelWidth: 150,
	/** Room for the horizontal scrollbar of the chart panel. */
	scrollbar: 12,
} as const;

export interface GanttObjectiveRow {
	kind: "objective";
	id: string;
	branch: Branch;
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

export type GanttRow = GanttObjectiveRow | GanttPackageRow;

/** Days from the start of the timeline to today, or undefined when today is outside it. */
export function todayOffset(
	startMs: number,
	days: number,
	now: Date,
): number | undefined {
	const offset = daysBetween(new Date(startMs), todayUtc(now));
	return offset >= 0 && offset < days ? offset : undefined;
}
