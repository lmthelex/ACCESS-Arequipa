/**
 * Decides which content goes on which slide of each tab. The heights here
 * mirror the markup of the components, in PDF points.
 */

import { confidenceLabels } from "./confidence";
import type {
	Branch,
	DeckData,
	ObjectiveView,
	QuestionView,
	WorkPackageView,
} from "./data";
import type { GanttRow } from "./gantt";
import { ganttMeasure } from "./gantt";
import {
	contentArea,
	fontPt,
	type GroupBlock,
	paginate,
	paginateGroups,
	textHeight,
} from "./paginate";

/** Shared measures of the components, in PDF points. */
const measure = {
	columnGap: 12,
	/** Column heading of Generalities and WBS, with its rule and margin. */
	columnHeading: fontPt.subtitle * 1.3 + 2 + 1.5 + 6,
	/** Card border, vertical padding, header row and gap above the text. */
	cardChrome: 2 + 8 + 15 + 2,
	cardGap: 4,
	cardPaddingX: 6 + 1,
	nestedIndent: 10,
	/** Work package card: borders, vertical padding, header row and gaps between its lines. */
	packageChrome: 2 + 8 + 15 + 3 * 2,
	packageBorder: 3,
};

const columnWidth = (contentArea.width - measure.columnGap) / 2;
const cardTextWidth = columnWidth - 2 * measure.cardPaddingX;
const packageTextWidth =
	columnWidth -
	measure.nestedIndent -
	measure.packageBorder -
	2 * measure.cardPaddingX;

function cardHeight(text: string, size: number, width: number): number {
	return measure.cardChrome + textHeight(text, size, width) + measure.cardGap;
}

/** A continued header shows only its ID, since its statement is on the slide before. */
const compactCardHeight = measure.cardChrome - 2 + measure.cardGap;

/** The dependency line of a work package card, shared with WorkPackageCard.astro. */
export function dependenciesText(workPackage: WorkPackageView): string {
	return workPackage.depends_on.length > 0
		? `Depends on ${workPackage.depends_on.join(", ")}`
		: "No dependencies";
}

/** The deliverable line, with the bold "Deliverable" label in front. */
export function deliverableText(workPackage: WorkPackageView): string {
	return `Deliverable ${workPackage.deliverable}`;
}

function packageHeight(workPackage: WorkPackageView): number {
	const lines = [
		workPackage.package,
		deliverableText(workPackage),
		dependenciesText(workPackage),
	];
	return (
		measure.packageChrome +
		lines.reduce(
			(sum, line) => sum + textHeight(line, fontPt.small, packageTextWidth),
			0,
		) +
		measure.cardGap
	);
}

/** Names the parent of an objective, such as "Answers RQ1" or "Serves GO". */
export function objectiveParentLabel(
	objective: ObjectiveView,
	continued = false,
): string {
	const verb = objective.branch === "research" ? "Answers" : "Serves";
	const label = `${verb} ${objective.parent.id}`;
	return continued ? `${label}, continued` : label;
}

// Generalities

export type GeneralitiesBlock = GroupBlock<QuestionView, ObjectiveView>;

export interface GeneralitiesSlide {
	showGeneralObjective: boolean;
	research: GeneralitiesBlock[];
	engineering: ObjectiveView[];
}

export function generalObjectiveHeight(deck: DeckData): number {
	return (
		cardHeight(
			deck.generalObjective.statement,
			fontPt.body,
			contentArea.width - 2 * measure.cardPaddingX,
		) + 6
	);
}

export function planGeneralities(deck: DeckData): GeneralitiesSlide[] {
	const goHeight = generalObjectiveHeight(deck);
	const capacityOf = (page: number) =>
		contentArea.height - measure.columnHeading - (page === 0 ? goHeight : 0);

	const research = paginateGroups(
		deck.researchQuestions.map((question) => ({
			header: question,
			children: question.objectives,
		})),
		(question, continued) =>
			continued
				? compactCardHeight
				: cardHeight(question.statement, fontPt.body, cardTextWidth),
		(objective) =>
			cardHeight(
				objective.statement,
				fontPt.small,
				cardTextWidth - measure.nestedIndent,
			),
		capacityOf,
	);
	const engineering = paginate(
		deck.engineeringObjectives,
		(objective) => cardHeight(objective.statement, fontPt.body, cardTextWidth),
		capacityOf,
	);
	const total = Math.max(research.length, engineering.length);

	return Array.from({ length: total }, (_, index) => ({
		showGeneralObjective: index === 0,
		research: research[index] ?? [],
		engineering: engineering[index] ?? [],
	}));
}

// WBS

export type WbsBlock = GroupBlock<ObjectiveView, WorkPackageView>;

export interface WbsSlide {
	branch: Branch;
	/** The research question of a research slide, named in the heading. */
	question: QuestionView | undefined;
	/** Whether the slide opens its question, which then shows in full above the columns. */
	opensQuestion: boolean;
	columns: [WbsBlock[], WbsBlock[]];
}

function objectiveGroups(objectives: readonly ObjectiveView[]) {
	return objectives.map((objective) => ({
		header: objective,
		children: objective.workPackages,
	}));
}

function objectiveHeaderHeight(
	objective: ObjectiveView,
	continued: boolean,
): number {
	return continued
		? compactCardHeight
		: cardHeight(objective.statement, fontPt.small, cardTextWidth);
}

/** Fills columns one after another, two to a slide. */
function wbsColumns(
	objectives: readonly ObjectiveView[],
	capacityOfSlide: (slide: number) => number,
): [WbsBlock[], WbsBlock[]][] {
	const columns = paginateGroups(
		objectiveGroups(objectives),
		objectiveHeaderHeight,
		packageHeight,
		(column) => capacityOfSlide(Math.floor(column / 2)),
	);
	const slides: [WbsBlock[], WbsBlock[]][] = [];
	for (let index = 0; index < columns.length; index += 2) {
		slides.push([columns[index] ?? [], columns[index + 1] ?? []]);
	}
	return slides;
}

function questionHeight(question: QuestionView): number {
	return (
		cardHeight(
			question.statement,
			fontPt.body,
			contentArea.width - 2 * measure.cardPaddingX,
		) + 6
	);
}

/**
 * Each slide shows one branch across both columns. Research starts a new
 * slide at each research question, shown in full on its first slide, and engineering
 * follows in its own slides.
 */
export function planWbs(deck: DeckData): WbsSlide[] {
	const available = contentArea.height - measure.columnHeading;
	const slides: WbsSlide[] = [];

	for (const question of deck.researchQuestions) {
		const pages = wbsColumns(
			question.objectives,
			(slide) => available - (slide === 0 ? questionHeight(question) : 0),
		);
		pages.forEach((columns, index) => {
			slides.push({
				branch: "research",
				question,
				opensQuestion: index === 0,
				columns,
			});
		});
	}
	for (const columns of wbsColumns(
		deck.engineeringObjectives,
		() => available,
	)) {
		slides.push({
			branch: "engineering",
			question: undefined,
			opensQuestion: false,
			columns,
		});
	}
	return slides;
}

// Traceability

/** Column widths of the traceability table, in PDF points. */
export const traceColumns = {
	id: 44,
	confidence: 74,
	workPackages: 150,
	cellPaddingX: 4,
};

export type TraceRow = GroupBlock<QuestionView, ObjectiveView>;

export interface TraceabilitySlide {
	branch: Branch;
	rows: TraceRow[];
}

/** The work packages cell of an objective, shared with the page. */
export function workPackagesText(objective: ObjectiveView): string {
	return objective.workPackages.length > 0
		? objective.workPackages.map((workPackage) => workPackage.id).join(", ")
		: "Gap, no work packages";
}

const traceCell = {
	paddingY: 2 * 4,
	statementWidth:
		contentArea.width -
		traceColumns.id -
		traceColumns.confidence -
		traceColumns.workPackages -
		2 * traceColumns.cellPaddingX,
	workPackagesWidth: traceColumns.workPackages - 2 * traceColumns.cellPaddingX,
};

/** The table heading row, the caption under the table and the table frame. */
const traceTableChrome =
	fontPt.label * 1.3 + traceCell.paddingY + fontPt.small * 1.3 + 4 + 2;

function traceRowHeight(objective: ObjectiveView): number {
	return (
		Math.max(
			15,
			textHeight(objective.statement, fontPt.small, traceCell.statementWidth),
			textHeight(
				workPackagesText(objective),
				fontPt.small,
				traceCell.workPackagesWidth,
			),
		) +
		traceCell.paddingY +
		0.5
	);
}

function traceQuestionHeight(question: QuestionView, continued: boolean) {
	const text = continued
		? `${question.id}, continued`
		: `${question.id} ${question.statement}`;
	return (
		textHeight(
			text,
			fontPt.small,
			contentArea.width - 2 * traceColumns.cellPaddingX,
		) +
		traceCell.paddingY +
		0.5
	);
}

/**
 * One table per slide, research first, grouped under its research
 * questions, then engineering. The links come from the objective field of
 * each work package.
 */
export function planTraceability(deck: DeckData): TraceabilitySlide[] {
	const capacity = () => contentArea.height - traceTableChrome;
	const research = paginateGroups(
		deck.researchQuestions.map((question) => ({
			header: question,
			children: question.objectives,
		})),
		traceQuestionHeight,
		traceRowHeight,
		capacity,
	);
	const engineering = paginate(
		deck.engineeringObjectives,
		traceRowHeight,
		capacity,
	);
	return [
		...research.map((rows) => ({ branch: "research" as const, rows })),
		...engineering.map((objectives) => ({
			branch: "engineering" as const,
			rows: objectives.map((child) => ({ kind: "child" as const, child })),
		})),
	];
}

// Schedule

/**
 * Rows of the Gantt chart, grouped by objective, research first. Every
 * slide keeps the same time axis, so only the rows are split, and
 * engineering starts on a slide of its own.
 */
export function planSchedule(deck: DeckData): WbsBlock[][] {
	const capacity = () =>
		contentArea.height -
		ganttMeasure.axisHeight -
		ganttMeasure.scrollbar -
		(fontPt.small * 1.3 + 6);
	return paginateGroups(
		[
			...objectiveGroups(deck.researchObjectives),
			...objectiveGroups(deck.engineeringObjectives),
		],
		() => ganttMeasure.rowHeight,
		() => ganttMeasure.rowHeight,
		capacity,
		(group, previous) => group.header.branch !== previous.header.branch,
	);
}

/** The rows of one schedule slide, as plain data for the Gantt island. */
export function toGanttRows(blocks: readonly WbsBlock[]): GanttRow[] {
	return blocks.map((block) => {
		if (block.kind === "header") {
			const packages = block.header.workPackages;
			return {
				kind: "objective",
				id: block.header.id,
				branch: block.header.branch,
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
		const workPackage = block.child;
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
	});
}
