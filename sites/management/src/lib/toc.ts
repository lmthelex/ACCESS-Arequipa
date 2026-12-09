/**
 * The tables of contents of the tabs. Each entry points at the HTML id of a
 * section title on the page: a lowercase word for a section, such as
 * research, or a data ID, such as RQ1 or RO1.2.
 */
import type { ManagementView, ObjectiveView } from "./data";
import { branchLabels } from "./gantt";

export interface TocEntry {
	id: string;
	label: string;
	children: TocEntry[];
}

function objectiveEntry(objective: ObjectiveView): TocEntry {
	return { id: objective.id, label: objective.id, children: [] };
}

/** Research, with its questions and their objectives, then engineering. */
function objectiveTree(view: ManagementView): TocEntry[] {
	return [
		{
			id: "research",
			label: branchLabels.research,
			children: view.researchQuestions.map((question) => ({
				id: question.id,
				label: question.id,
				children: question.objectives.map(objectiveEntry),
			})),
		},
		{
			id: "engineering",
			label: branchLabels.engineering,
			children: view.engineeringObjectives.map(objectiveEntry),
		},
	];
}

export function methodologyToc(): TocEntry[] {
	return [{ id: "methodology", label: "Methodology", children: [] }];
}

export function generalitiesToc(view: ManagementView): TocEntry[] {
	return [
		{ id: "general-objective", label: "General objective", children: [] },
		...objectiveTree(view),
	];
}

export function wbsToc(view: ManagementView): TocEntry[] {
	return objectiveTree(view);
}

/** The chart has no rows for the research questions, so objectives sit under their branch. */
export function scheduleToc(view: ManagementView): TocEntry[] {
	return [
		{
			id: "research",
			label: branchLabels.research,
			children: view.researchObjectives.map(objectiveEntry),
		},
		{
			id: "engineering",
			label: branchLabels.engineering,
			children: view.engineeringObjectives.map(objectiveEntry),
		},
	];
}
