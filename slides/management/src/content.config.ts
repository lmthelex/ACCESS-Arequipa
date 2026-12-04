import { defineCollection } from "astro:content";
import { file } from "astro/loaders";
import {
	dataFiles,
	engineeringObjectiveSchema,
	generalObjectiveSchema,
	type ManagementData,
	researchObjectiveSchema,
	researchQuestionSchema,
	workPackageSchema,
} from "./lib/schemas";
import {
	checkUniqueIds,
	DataValidationError,
	parseDataFile,
} from "./lib/validate";

/** The data folder, relative to slides/management. */
const dataFolder = "../../data/management";

/**
 * Each collection reads one YAML file with the shared parser, so Astro and
 * scripts/validate.ts read the files the same way. VAL-DATA-1 runs here,
 * because the content store keeps only one entry per id.
 */
function dataLoader(key: keyof ManagementData) {
	const fileName = dataFiles[key];
	return file(`${dataFolder}/${fileName}`, {
		parser: (text) => {
			const entries = parseDataFile(fileName, text);
			const issues = checkUniqueIds(fileName, entries);
			if (issues.length > 0) throw new DataValidationError(issues);
			return entries;
		},
	});
}

export const collections = {
	generalObjectives: defineCollection({
		loader: dataLoader("generalObjectives"),
		schema: generalObjectiveSchema,
	}),
	researchQuestions: defineCollection({
		loader: dataLoader("researchQuestions"),
		schema: researchQuestionSchema,
	}),
	researchObjectives: defineCollection({
		loader: dataLoader("researchObjectives"),
		schema: researchObjectiveSchema,
	}),
	engineeringObjectives: defineCollection({
		loader: dataLoader("engineeringObjectives"),
		schema: engineeringObjectiveSchema,
	}),
	workPackages: defineCollection({
		loader: dataLoader("workPackages"),
		schema: workPackageSchema,
	}),
};
