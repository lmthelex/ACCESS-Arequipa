/**
 * The validation rules of docs/sites/data_files.md, one check per rule.
 * Each check returns the issues it finds, and validateData runs them all.
 */
import { parse, YAMLParseError } from "yaml";
import { isWorkingDay, parseDate } from "./dates";
import {
	dataFiles,
	type ManagementData,
	type ResearchObjective,
	type WorkPackage,
} from "./schemas";

export interface ValidationIssue {
	file: string;
	entryId: string;
	rule: string;
	message: string;
}

/** Formats an issue as VAL-CODE-10 asks, naming the file, the entry and the rule. */
export function formatIssue(issue: ValidationIssue): string {
	return `${issue.file}, ${issue.entryId}, ${issue.rule}, ${issue.message}`;
}

/** One entry of a data file, as read before the schemas check its fields. */
export type RawEntry = Record<string, unknown> & { id: string };

export class DataValidationError extends Error {
	readonly issues: ValidationIssue[];

	constructor(issues: ValidationIssue[]) {
		super(
			`The data in data/management is invalid.\n${issues.map(formatIssue).join("\n")}`,
		);
		this.name = "DataValidationError";
		this.issues = issues;
	}
}

/** Used when a broken rule concerns a whole file and no single entry. */
const noEntry = "none";

const allowedColors = ["green", "yellow", "red"] as const;

const idPatterns: Record<keyof ManagementData, RegExp> = {
	generalObjectives: /^GO$/,
	researchQuestions: /^RQ\d+$/,
	researchObjectives: /^RO\d+\.\d+$/,
	engineeringObjectives: /^EO\d+$/,
	workPackages: /^WP-(R\d+\.\d+\.\d+|E\d+\.\d+)$/,
};

/**
 * Parses the text of one data file. The conventions in data_files.md ask for a
 * top-level list of entries, each with an id, and no wrapper keys.
 */
export function parseDataFile(file: string, text: string): RawEntry[] {
	let parsed: unknown;
	try {
		parsed = parse(text);
	} catch (error) {
		if (!(error instanceof YAMLParseError)) throw error;
		const position = error.linePos?.[0];
		throw new DataValidationError([
			{
				file,
				entryId: noEntry,
				rule: "syntax",
				message: position
					? `is not valid YAML at line ${position.line}, column ${position.col}`
					: "is not valid YAML",
			},
		]);
	}
	if (!Array.isArray(parsed)) {
		throw new DataValidationError([
			{
				file,
				entryId: noEntry,
				rule: "structure",
				message: "is not a top-level YAML list of entries",
			},
		]);
	}
	const issues: ValidationIssue[] = [];
	const entries: RawEntry[] = [];
	parsed.forEach((item: unknown, index) => {
		if (typeof item !== "object" || item === null || Array.isArray(item)) {
			issues.push({
				file,
				entryId: `item ${index + 1}`,
				rule: "structure",
				message: "is not an entry with fields",
			});
			return;
		}
		const entry = item as Record<string, unknown>;
		const id = entry.id;
		if (typeof id !== "string") {
			issues.push({
				file,
				entryId: `item ${index + 1}`,
				rule: "structure",
				message: "has no text id field",
			});
			return;
		}
		entries.push({ ...entry, id });
	});
	if (issues.length > 0) throw new DataValidationError(issues);
	return entries;
}

/** VAL-DATA-1. IDs are unique within each file. */
export function checkUniqueIds(
	file: string,
	entries: ReadonlyArray<{ id: unknown }>,
): ValidationIssue[] {
	const seen = new Set<unknown>();
	const issues: ValidationIssue[] = [];
	for (const entry of entries) {
		if (seen.has(entry.id)) {
			issues.push({
				file,
				entryId: String(entry.id),
				rule: "VAL-DATA-1",
				message: "appears more than once in the file",
			});
		}
		seen.add(entry.id);
	}
	return issues;
}

/** VAL-DATA-2. Every id matches the pattern of its file. */
export function checkIdPatterns(data: ManagementData): ValidationIssue[] {
	const issues: ValidationIssue[] = [];
	for (const key of Object.keys(idPatterns) as (keyof ManagementData)[]) {
		for (const entry of data[key]) {
			if (!idPatterns[key].test(entry.id)) {
				issues.push({
					file: dataFiles[key],
					entryId: entry.id,
					rule: "VAL-DATA-2",
					message: `does not match the pattern ${idPatterns[key].source}`,
				});
			}
		}
	}
	return issues;
}

/** VAL-DATA-3. general_objective.yaml has exactly one entry, and its id is GO. */
export function checkGeneralObjective(data: ManagementData): ValidationIssue[] {
	const file = dataFiles.generalObjectives;
	const entries = data.generalObjectives;
	const first = entries[0];
	if (entries.length !== 1 || first === undefined) {
		return [
			{
				file,
				entryId: noEntry,
				rule: "VAL-DATA-3",
				message: `has ${entries.length} entries instead of exactly one`,
			},
		];
	}
	if (first.id !== "GO") {
		return [
			{
				file,
				entryId: first.id,
				rule: "VAL-DATA-3",
				message: "is the only entry, but its id is not GO",
			},
		];
	}
	return [];
}

/** VAL-DATA-4. The question of every research objective exists. */
export function checkQuestionsExist(data: ManagementData): ValidationIssue[] {
	const questions = new Set(data.researchQuestions.map((entry) => entry.id));
	return data.researchObjectives
		.filter((objective) => !questions.has(objective.question))
		.map((objective) => ({
			file: dataFiles.researchObjectives,
			entryId: objective.id,
			rule: "VAL-DATA-4",
			message: `question ${objective.question} is not an existing research question`,
		}));
}

/** The question an objective id points to, so RO2.3 belongs to RQ2. */
function questionOf(objective: ResearchObjective): string | undefined {
	const match = /^RO(\d+)\./.exec(objective.id);
	return match ? `RQ${match[1]}` : undefined;
}

/** VAL-DATA-5. The question of every research objective matches its ID. */
export function checkQuestionsMatchIds(
	data: ManagementData,
): ValidationIssue[] {
	return data.researchObjectives
		.filter((objective) => {
			const expected = questionOf(objective);
			return expected !== undefined && objective.question !== expected;
		})
		.map((objective) => ({
			file: dataFiles.researchObjectives,
			entryId: objective.id,
			rule: "VAL-DATA-5",
			message: `question is ${objective.question}, but its ID asks for ${questionOf(objective)}`,
		}));
}

/** VAL-DATA-6. The objective of every work package exists. */
export function checkObjectivesExist(data: ManagementData): ValidationIssue[] {
	const objectives = new Set([
		...data.researchObjectives.map((entry) => entry.id),
		...data.engineeringObjectives.map((entry) => entry.id),
	]);
	return data.workPackages
		.filter((workPackage) => !objectives.has(workPackage.objective))
		.map((workPackage) => ({
			file: dataFiles.workPackages,
			entryId: workPackage.id,
			rule: "VAL-DATA-6",
			message: `objective ${workPackage.objective} is not an existing research or engineering objective`,
		}));
}

/** The objective a work package id points to, so WP-R1.2.3 serves RO1.2 and WP-E4.2 serves EO4. */
function objectiveOf(workPackage: WorkPackage): string | undefined {
	const research = /^WP-R(\d+\.\d+)\.\d+$/.exec(workPackage.id);
	if (research) return `RO${research[1]}`;
	const engineering = /^WP-E(\d+)\.\d+$/.exec(workPackage.id);
	if (engineering) return `EO${engineering[1]}`;
	return undefined;
}

/** VAL-DATA-7. The objective of every work package matches its ID. */
export function checkObjectivesMatchIds(
	data: ManagementData,
): ValidationIssue[] {
	return data.workPackages
		.filter((workPackage) => {
			const expected = objectiveOf(workPackage);
			return expected !== undefined && workPackage.objective !== expected;
		})
		.map((workPackage) => ({
			file: dataFiles.workPackages,
			entryId: workPackage.id,
			rule: "VAL-DATA-7",
			message: `objective is ${workPackage.objective}, but its ID asks for ${objectiveOf(workPackage)}`,
		}));
}

/** VAL-DATA-8. Every item in depends_on is an existing work package. */
export function checkDependenciesExist(
	data: ManagementData,
): ValidationIssue[] {
	const ids = new Set(data.workPackages.map((entry) => entry.id));
	return data.workPackages.flatMap((workPackage) =>
		workPackage.depends_on
			.filter((dependency) => !ids.has(dependency))
			.map((dependency) => ({
				file: dataFiles.workPackages,
				entryId: workPackage.id,
				rule: "VAL-DATA-8",
				message: `depends_on lists ${dependency}, which is not an existing work package`,
			})),
	);
}

/** VAL-DATA-9. The dependencies have no cycles, and no package depends on itself. */
export function checkNoCycles(data: ManagementData): ValidationIssue[] {
	const byId = new Map(data.workPackages.map((entry) => [entry.id, entry]));
	const state = new Map<string, "visiting" | "done">();
	const issues: ValidationIssue[] = [];

	const visit = (id: string, path: string[]): void => {
		state.set(id, "visiting");
		for (const dependency of byId.get(id)?.depends_on ?? []) {
			if (!byId.has(dependency)) continue; // VAL-DATA-8 reports it
			if (state.get(dependency) === "visiting") {
				const cycle = [...path.slice(path.indexOf(dependency)), dependency];
				issues.push({
					file: dataFiles.workPackages,
					entryId: id,
					rule: "VAL-DATA-9",
					message: `is part of the dependency cycle ${cycle.join(" then ")}`,
				});
			} else if (!state.has(dependency)) {
				visit(dependency, [...path, dependency]);
			}
		}
		state.set(id, "done");
	};

	for (const workPackage of data.workPackages) {
		if (!state.has(workPackage.id)) visit(workPackage.id, [workPackage.id]);
	}
	return issues;
}

/** VAL-DATA-10. The start of every work package is on or before its end. */
export function checkStartBeforeEnd(data: ManagementData): ValidationIssue[] {
	return data.workPackages
		.filter((workPackage) => {
			const start = parseDate(workPackage.start);
			const end = parseDate(workPackage.end);
			return start !== undefined && end !== undefined && start > end;
		})
		.map((workPackage) => ({
			file: dataFiles.workPackages,
			entryId: workPackage.id,
			rule: "VAL-DATA-10",
			message: `starts on ${workPackage.start}, after its end on ${workPackage.end}`,
		}));
}

/** VAL-DATA-11. Every work package starts after each of its dependencies ends. */
export function checkStartsAfterDependencies(
	data: ManagementData,
): ValidationIssue[] {
	const byId = new Map(data.workPackages.map((entry) => [entry.id, entry]));
	return data.workPackages.flatMap((workPackage) => {
		const start = parseDate(workPackage.start);
		if (start === undefined) return [];
		return workPackage.depends_on.flatMap((dependencyId) => {
			const dependency = byId.get(dependencyId);
			const dependencyEnd = dependency ? parseDate(dependency.end) : undefined;
			if (dependency === undefined || dependencyEnd === undefined) return [];
			if (start > dependencyEnd) return [];
			return [
				{
					file: dataFiles.workPackages,
					entryId: workPackage.id,
					rule: "VAL-DATA-11",
					message: `starts on ${workPackage.start}, but its dependency ${dependencyId} ends on ${dependency.end}`,
				},
			];
		});
	});
}

/** VAL-DATA-12. The start and end of every work package fall on a working day. */
export function checkWorkingDays(data: ManagementData): ValidationIssue[] {
	return data.workPackages.flatMap((workPackage) =>
		(["start", "end"] as const).flatMap((field) => {
			const date = parseDate(workPackage[field]);
			if (date === undefined || isWorkingDay(date)) return [];
			return [
				{
					file: dataFiles.workPackages,
					entryId: workPackage.id,
					rule: "VAL-DATA-12",
					message: `${field} ${workPackage[field]} falls on a weekend`,
				},
			];
		}),
	);
}

/** VAL-DATA-13. Every color is green, yellow or red. */
export function checkColors(data: ManagementData): ValidationIssue[] {
	const groups = [
		["researchObjectives", data.researchObjectives],
		["engineeringObjectives", data.engineeringObjectives],
		["workPackages", data.workPackages],
	] as const;
	return groups.flatMap(([key, entries]) =>
		entries
			.filter(
				(entry) => !(allowedColors as readonly string[]).includes(entry.color),
			)
			.map((entry) => ({
				file: dataFiles[key],
				entryId: entry.id,
				rule: "VAL-DATA-13",
				message: `color ${entry.color} is not green, yellow or red`,
			})),
	);
}

/** VAL-DATA-14. The progress of every work package is between 0 and 100. */
export function checkProgress(data: ManagementData): ValidationIssue[] {
	return data.workPackages
		.filter(
			(workPackage) => workPackage.progress < 0 || workPackage.progress > 100,
		)
		.map((workPackage) => ({
			file: dataFiles.workPackages,
			entryId: workPackage.id,
			rule: "VAL-DATA-14",
			message: `progress ${workPackage.progress} is not between 0 and 100`,
		}));
}

/** Runs every rule. VAL-DATA-1 runs on the raw lists, because loading drops duplicate IDs. */
export function validateData(data: ManagementData): ValidationIssue[] {
	return [
		...(Object.keys(dataFiles) as (keyof ManagementData)[]).flatMap((key) =>
			checkUniqueIds(dataFiles[key], data[key]),
		),
		...checkIdPatterns(data),
		...checkGeneralObjective(data),
		...checkQuestionsExist(data),
		...checkQuestionsMatchIds(data),
		...checkObjectivesExist(data),
		...checkObjectivesMatchIds(data),
		...checkDependenciesExist(data),
		...checkNoCycles(data),
		...checkStartBeforeEnd(data),
		...checkStartsAfterDependencies(data),
		...checkWorkingDays(data),
		...checkColors(data),
		...checkProgress(data),
	];
}
