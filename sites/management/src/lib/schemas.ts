/**
 * One Zod schema per data file, matching the field tables in
 * docs/sites/data_files.md. The schemas check field types and required
 * fields. The rules across entries and files live in validate.ts.
 */
import { z } from "astro/zod";
import { parseDate } from "./dates";

const text = z.string().trim().min(1, "must not be empty");

const date = z.string().refine((value) => parseDate(value) !== undefined, {
	message: "must be a real date written as DD-MM-YYYY",
});

export const generalObjectiveSchema = z.strictObject({
	id: text,
	statement: text,
});

export const researchQuestionSchema = z.strictObject({
	id: text,
	statement: text,
});

export const researchObjectiveSchema = z.strictObject({
	id: text,
	question: text,
	color: text,
	statement: text,
});

export const engineeringObjectiveSchema = z.strictObject({
	id: text,
	color: text,
	statement: text,
});

export const workPackageSchema = z.strictObject({
	id: text,
	objective: text,
	color: text,
	package: text,
	start: date,
	end: date,
	deliverable: text,
	progress: z.number(),
	depends_on: z.array(text),
});

export type GeneralObjective = z.infer<typeof generalObjectiveSchema>;
export type ResearchQuestion = z.infer<typeof researchQuestionSchema>;
export type ResearchObjective = z.infer<typeof researchObjectiveSchema>;
export type EngineeringObjective = z.infer<typeof engineeringObjectiveSchema>;
export type WorkPackage = z.infer<typeof workPackageSchema>;

/** The entries of every data file, in file order. */
export interface ManagementData {
	generalObjectives: GeneralObjective[];
	researchQuestions: ResearchQuestion[];
	researchObjectives: ResearchObjective[];
	engineeringObjectives: EngineeringObjective[];
	workPackages: WorkPackage[];
}

/** The data file behind each key of ManagementData, relative to data/management. */
export const dataFiles = {
	generalObjectives: "general_objective.yaml",
	researchQuestions: "research/questions.yaml",
	researchObjectives: "research/objectives.yaml",
	engineeringObjectives: "engineering/objectives.yaml",
	workPackages: "wbs.yaml",
} as const satisfies Record<keyof ManagementData, string>;

export const schemas = {
	generalObjectives: generalObjectiveSchema,
	researchQuestions: researchQuestionSchema,
	researchObjectives: researchObjectiveSchema,
	engineeringObjectives: engineeringObjectiveSchema,
	workPackages: workPackageSchema,
} as const;
