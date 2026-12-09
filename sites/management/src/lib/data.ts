/**
 * Loads the content collections, validates them and joins them into the
 * shapes the pages need. Pages call getManagementData and pass the result
 * down to components as props.
 */
import { getCollection } from "astro:content";
import {
	addDays,
	countWorkingDays,
	daysBetween,
	formatDate,
	isWorkingDay,
	mondayOnOrBefore,
	monthName,
	requireDate,
} from "./dates";
import { sortById } from "./ids";
import type {
	GeneralObjective,
	ManagementData,
	ResearchQuestion,
	WorkPackage,
} from "./schemas";
import { DataValidationError, validateData } from "./validate";

export type Confidence = "green" | "yellow" | "red";
export type Branch = "research" | "engineering";

/** A parent item, as shown next to its children. */
export interface ParentRef {
	id: string;
	statement: string;
}

export interface WorkPackageView extends Omit<WorkPackage, "color"> {
	color: Confidence;
	branch: Branch;
	parent: ParentRef;
	startLabel: string;
	endLabel: string;
	/** Days from the start of the timeline to the start of the package. */
	startDay: number;
	/** Days from the start of the timeline to the day after the package ends. */
	endDay: number;
	workingDays: number;
}

export interface ObjectiveView {
	id: string;
	statement: string;
	color: Confidence;
	branch: Branch;
	parent: ParentRef;
	workPackages: WorkPackageView[];
}

export interface QuestionView extends ResearchQuestion {
	parent: ParentRef;
	objectives: ObjectiveView[];
}

export interface TimelineMonth {
	label: string;
	startDay: number;
	days: number;
}

export interface TimelineWeek {
	label: string;
	startDay: number;
}

/** The time axis of the schedule, starting on the Monday before the first package. */
export interface Timeline {
	startMs: number;
	days: number;
	weekendDays: number[];
	weeks: TimelineWeek[];
	months: TimelineMonth[];
	startLabel: string;
	endLabel: string;
}

export interface ManagementView {
	generalObjective: GeneralObjective;
	researchQuestions: QuestionView[];
	researchObjectives: ObjectiveView[];
	engineeringObjectives: ObjectiveView[];
	workPackages: WorkPackageView[];
	timeline: Timeline;
}

async function loadManagementData(): Promise<ManagementData> {
	const [
		generalObjectives,
		researchQuestions,
		researchObjectives,
		engineeringObjectives,
		workPackages,
	] = await Promise.all([
		getCollection("generalObjectives"),
		getCollection("researchQuestions"),
		getCollection("researchObjectives"),
		getCollection("engineeringObjectives"),
		getCollection("workPackages"),
	]);
	return {
		generalObjectives: sortById(generalObjectives.map((entry) => entry.data)),
		researchQuestions: sortById(researchQuestions.map((entry) => entry.data)),
		researchObjectives: sortById(researchObjectives.map((entry) => entry.data)),
		engineeringObjectives: sortById(
			engineeringObjectives.map((entry) => entry.data),
		),
		workPackages: sortById(workPackages.map((entry) => entry.data)),
	};
}

function asConfidence(color: string): Confidence {
	if (color === "green" || color === "yellow" || color === "red") return color;
	// validateData reports this first, so reaching it means a bug in the rules.
	throw new Error(`Unexpected color ${color} after validation`);
}

function buildTimeline(workPackages: WorkPackage[]): Timeline {
	const starts = workPackages.map((entry) => requireDate(entry.start));
	const ends = workPackages.map((entry) => requireDate(entry.end));
	const first = new Date(Math.min(...starts.map((date) => date.getTime())));
	const last = new Date(Math.max(...ends.map((date) => date.getTime())));
	const start = mondayOnOrBefore(first);
	// The axis ends on the Sunday after the last package, so it shows whole weeks.
	const end = addDays(mondayOnOrBefore(last), 7);
	const days = daysBetween(start, end);

	const weekendDays: number[] = [];
	const weeks: TimelineWeek[] = [];
	const months: TimelineMonth[] = [];
	for (let offset = 0; offset < days; offset += 1) {
		const day = addDays(start, offset);
		if (!isWorkingDay(day)) weekendDays.push(offset);
		if (day.getUTCDay() === 1) {
			weeks.push({ label: String(day.getUTCDate()), startDay: offset });
		}
		const label = monthName(day);
		const current = months.at(-1);
		if (current?.label === label) current.days += 1;
		else months.push({ label, startDay: offset, days: 1 });
	}

	return {
		startMs: start.getTime(),
		days,
		weekendDays,
		weeks,
		months,
		startLabel: formatDate(first),
		endLabel: formatDate(last),
	};
}

/** Loads, validates and joins the management data. Invalid data stops the build. */
export async function getManagementData(): Promise<ManagementView> {
	const data = await loadManagementData();
	const issues = validateData(data);
	if (issues.length > 0) throw new DataValidationError(issues);

	const generalObjective = data.generalObjectives[0];
	if (generalObjective === undefined) {
		throw new Error("general_objective.yaml has no entry after validation");
	}
	const goRef: ParentRef = {
		id: generalObjective.id,
		statement: generalObjective.statement,
	};
	const timeline = buildTimeline(data.workPackages);
	const timelineStart = new Date(timeline.startMs);

	const objectiveRefs = new Map<string, ParentRef>(
		[...data.researchObjectives, ...data.engineeringObjectives].map((entry) => [
			entry.id,
			{ id: entry.id, statement: entry.statement },
		]),
	);
	const researchIds = new Set(data.researchObjectives.map((entry) => entry.id));

	const workPackages: WorkPackageView[] = data.workPackages.map((entry) => {
		const start = requireDate(entry.start);
		const end = requireDate(entry.end);
		const parent = objectiveRefs.get(entry.objective);
		if (parent === undefined) {
			throw new Error(`${entry.id} has no objective after validation`);
		}
		return {
			...entry,
			color: asConfidence(entry.color),
			branch: researchIds.has(entry.objective) ? "research" : "engineering",
			parent,
			startLabel: formatDate(start),
			endLabel: formatDate(end),
			startDay: daysBetween(timelineStart, start),
			endDay: daysBetween(timelineStart, end) + 1,
			workingDays: countWorkingDays(start, end),
		};
	});

	const packagesOf = (objectiveId: string) =>
		workPackages.filter((entry) => entry.objective === objectiveId);

	const questionRefs = new Map<string, ParentRef>(
		data.researchQuestions.map((entry) => [
			entry.id,
			{ id: entry.id, statement: entry.statement },
		]),
	);

	const researchObjectives: ObjectiveView[] = data.researchObjectives.map(
		(entry) => {
			const parent = questionRefs.get(entry.question);
			if (parent === undefined) {
				throw new Error(`${entry.id} has no question after validation`);
			}
			return {
				id: entry.id,
				statement: entry.statement,
				color: asConfidence(entry.color),
				branch: "research",
				parent,
				workPackages: packagesOf(entry.id),
			};
		},
	);

	const engineeringObjectives: ObjectiveView[] = data.engineeringObjectives.map(
		(entry) => ({
			id: entry.id,
			statement: entry.statement,
			color: asConfidence(entry.color),
			branch: "engineering",
			parent: goRef,
			workPackages: packagesOf(entry.id),
		}),
	);

	const researchQuestions: QuestionView[] = data.researchQuestions.map(
		(entry) => ({
			...entry,
			parent: goRef,
			objectives: researchObjectives.filter(
				(objective) => objective.parent.id === entry.id,
			),
		}),
	);

	return {
		generalObjective,
		researchQuestions,
		researchObjectives,
		engineeringObjectives,
		workPackages,
		timeline,
	};
}
