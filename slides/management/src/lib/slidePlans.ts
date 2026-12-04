/**
 * Decides which content goes on which slide of each tab. The heights here
 * mirror the markup of the components, in PDF points.
 */
import type { DeckData, ObjectiveView, QuestionView } from "./data";
import { contentArea, fontPt, paginate, textHeight } from "./paginate";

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
};

const columnWidth = (contentArea.width - measure.columnGap) / 2;
const cardTextWidth = columnWidth - 2 * measure.cardPaddingX;

function cardHeight(text: string, size: number, width: number): number {
	return measure.cardChrome + textHeight(text, size, width) + measure.cardGap;
}

export type GeneralitiesBlock =
	| { kind: "question"; question: QuestionView; continued: boolean }
	| { kind: "objective"; objective: ObjectiveView };

export interface GeneralitiesSlide {
	showGeneralObjective: boolean;
	research: GeneralitiesBlock[];
	engineering: ObjectiveView[];
}

function blockHeight(block: GeneralitiesBlock): number {
	if (block.kind === "question") {
		// A continued question shows only its ID, since its statement is on the slide before.
		if (block.continued) return measure.cardChrome - 2 + measure.cardGap;
		return cardHeight(block.question.statement, fontPt.body, cardTextWidth);
	}
	return cardHeight(
		block.objective.statement,
		fontPt.small,
		cardTextWidth - measure.nestedIndent,
	);
}

/**
 * Lays out research questions with their objectives. When a question's
 * objectives continue on a new slide, the question is repeated there, so
 * every objective keeps its parent in view.
 */
function paginateResearch(
	questions: QuestionView[],
	capacityOf: (page: number) => number,
): GeneralitiesBlock[][] {
	const pages: GeneralitiesBlock[][] = [];
	let page: GeneralitiesBlock[] = [];
	let used = 0;
	const startPage = () => {
		pages.push(page);
		page = [];
		used = 0;
	};

	for (const question of questions) {
		const header: GeneralitiesBlock = {
			kind: "question",
			question,
			continued: false,
		};
		const first = question.objectives[0];
		// A question never stays alone at the bottom of a slide.
		const headerNeed =
			blockHeight(header) +
			(first ? blockHeight({ kind: "objective", objective: first }) : 0);
		if (page.length > 0 && used + headerNeed > capacityOf(pages.length)) {
			startPage();
		}
		page.push(header);
		used += blockHeight(header);

		for (const objective of question.objectives) {
			const block: GeneralitiesBlock = { kind: "objective", objective };
			if (used + blockHeight(block) > capacityOf(pages.length)) {
				startPage();
				const continued: GeneralitiesBlock = {
					kind: "question",
					question,
					continued: true,
				};
				page.push(continued);
				used += blockHeight(continued);
			}
			page.push(block);
			used += blockHeight(block);
		}
	}
	if (page.length > 0) pages.push(page);
	return pages;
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

	const research = paginateResearch(deck.researchQuestions, capacityOf);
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
