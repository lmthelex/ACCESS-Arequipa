/**
 * Validates the files in data/management without building the site.
 * Run it with `bun run validate`. It exits with code 1 when any rule fails.
 */
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dataFiles, type ManagementData, schemas } from "../src/lib/schemas";
import {
	DataValidationError,
	formatIssue,
	parseDataFile,
	type RawEntry,
	type ValidationIssue,
	validateData,
} from "../src/lib/validate";

const dataFolder = fileURLToPath(
	new URL("../../../data/management/", import.meta.url),
);

async function loadFile<Key extends keyof ManagementData>(
	key: Key,
	issues: ValidationIssue[],
): Promise<ManagementData[Key]> {
	const fileName = dataFiles[key];
	const text = await readFile(`${dataFolder}${fileName}`, "utf8");
	let entries: RawEntry[];
	try {
		entries = parseDataFile(fileName, text);
	} catch (error) {
		if (error instanceof DataValidationError) {
			issues.push(...error.issues);
			return [];
		}
		throw error;
	}
	const parsed: unknown[] = [];
	for (const entry of entries) {
		const result = schemas[key].safeParse(entry);
		if (result.success) {
			parsed.push(result.data);
			continue;
		}
		for (const problem of result.error.issues) {
			issues.push({
				file: fileName,
				entryId: String(entry.id),
				rule: "schema",
				message: `${problem.path.join(".") || "entry"} ${problem.message}`,
			});
		}
	}
	return parsed as ManagementData[Key];
}

const issues: ValidationIssue[] = [];
const data: ManagementData = {
	generalObjectives: await loadFile("generalObjectives", issues),
	researchQuestions: await loadFile("researchQuestions", issues),
	researchObjectives: await loadFile("researchObjectives", issues),
	engineeringObjectives: await loadFile("engineeringObjectives", issues),
	workPackages: await loadFile("workPackages", issues),
};
// The rules across files run only when every file loaded, since a file that
// failed would make every reference to it look broken.
if (issues.length === 0) issues.push(...validateData(data));

if (issues.length > 0) {
	console.error(issues.map(formatIssue).join("\n"));
	console.error(`\n${issues.length} validation issue(s) in data/management.`);
	process.exit(1);
}
console.log("The data in data/management passes every validation rule.");
