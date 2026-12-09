import { describe, expect, test } from "bun:test";
import {
	type ManagementData,
	type WorkPackage,
	workPackageSchema,
} from "./schemas";
import {
	DataValidationError,
	formatIssue,
	parseDataFile,
	validateData,
} from "./validate";

/** A small data set that passes every rule. Each test breaks one rule on purpose. */
function validData(): ManagementData {
	return {
		generalObjectives: [{ id: "GO", statement: "General objective" }],
		researchQuestions: [{ id: "RQ1", statement: "Question one" }],
		researchObjectives: [
			{ id: "RO1.1", question: "RQ1", color: "green", statement: "Objective" },
		],
		engineeringObjectives: [
			{ id: "EO1", color: "yellow", statement: "Engineering objective" },
		],
		workPackages: [
			workPackage({ id: "WP-R1.1.1", objective: "RO1.1" }),
			workPackage({
				id: "WP-R1.1.2",
				objective: "RO1.1",
				start: "14-12-2026",
				end: "18-12-2026",
				depends_on: ["WP-R1.1.1"],
			}),
			workPackage({ id: "WP-E1.1", objective: "EO1", color: "red" }),
		],
	};
}

function workPackage(fields: Partial<WorkPackage>): WorkPackage {
	return {
		id: "WP-R1.1.1",
		objective: "RO1.1",
		color: "green",
		package: "Package",
		start: "07-12-2026",
		end: "11-12-2026",
		deliverable: "Deliverable",
		progress: 0,
		depends_on: [],
		...fields,
	};
}

function rulesBroken(data: ManagementData): string[] {
	return validateData(data).map((issue) => issue.rule);
}

function packageAt(data: ManagementData, index: number): WorkPackage {
	const entry = data.workPackages[index];
	if (entry === undefined) throw new Error(`No work package at ${index}`);
	return entry;
}

describe("validateData", () => {
	test("accepts valid data", () => {
		expect(validateData(validData())).toEqual([]);
	});

	test("VAL-DATA-1 flags a duplicate id", () => {
		const data = validData();
		data.researchQuestions.push({ id: "RQ1", statement: "Again" });
		expect(rulesBroken(data)).toContain("VAL-DATA-1");
	});

	test("VAL-DATA-2 flags an id with the wrong pattern", () => {
		const data = validData();
		data.engineeringObjectives.push({
			id: "E7",
			color: "green",
			statement: "Wrong",
		});
		expect(rulesBroken(data)).toContain("VAL-DATA-2");
	});

	test("VAL-DATA-3 flags a second general objective", () => {
		const data = validData();
		data.generalObjectives.push({ id: "GO2", statement: "Another" });
		expect(rulesBroken(data)).toContain("VAL-DATA-3");
	});

	test("VAL-DATA-3 flags a general objective whose id is not GO", () => {
		const data = validData();
		data.generalObjectives = [{ id: "G1", statement: "Wrong id" }];
		expect(rulesBroken(data)).toContain("VAL-DATA-3");
	});

	test("VAL-DATA-4 flags a question that does not exist", () => {
		const data = validData();
		data.researchObjectives.push({
			id: "RO9.1",
			question: "RQ9",
			color: "green",
			statement: "Orphan",
		});
		expect(rulesBroken(data)).toContain("VAL-DATA-4");
	});

	test("VAL-DATA-5 flags a question that does not match the id", () => {
		const data = validData();
		data.researchQuestions.push({ id: "RQ2", statement: "Question two" });
		data.researchObjectives.push({
			id: "RO1.2",
			question: "RQ2",
			color: "green",
			statement: "Mismatch",
		});
		expect(rulesBroken(data)).toContain("VAL-DATA-5");
	});

	test("VAL-DATA-6 flags an objective that does not exist", () => {
		const data = validData();
		data.workPackages.push(workPackage({ id: "WP-E9.1", objective: "EO9" }));
		expect(rulesBroken(data)).toContain("VAL-DATA-6");
	});

	test("VAL-DATA-7 flags an objective that does not match the id", () => {
		const data = validData();
		data.workPackages.push(workPackage({ id: "WP-R1.1.3", objective: "EO1" }));
		expect(rulesBroken(data)).toContain("VAL-DATA-7");
	});

	test("VAL-DATA-8 flags a dependency that does not exist", () => {
		const data = validData();
		packageAt(data, 1).depends_on.push("WP-R1.9.9");
		const issues = validateData(data);
		expect(issues.map(formatIssue)).toContain(
			"wbs.yaml, WP-R1.1.2, VAL-DATA-8, depends_on lists WP-R1.9.9, which is not an existing work package",
		);
	});

	test("VAL-DATA-9 flags a dependency cycle", () => {
		const data = validData();
		packageAt(data, 0).depends_on.push("WP-R1.1.2");
		expect(rulesBroken(data)).toContain("VAL-DATA-9");
	});

	test("VAL-DATA-9 flags a package that depends on itself", () => {
		const data = validData();
		packageAt(data, 2).depends_on.push("WP-E1.1");
		expect(rulesBroken(data)).toContain("VAL-DATA-9");
	});

	test("VAL-DATA-10 flags a start after the end", () => {
		const data = validData();
		data.workPackages[2] = workPackage({
			id: "WP-E1.1",
			objective: "EO1",
			start: "11-12-2026",
			end: "07-12-2026",
		});
		expect(rulesBroken(data)).toContain("VAL-DATA-10");
	});

	test("VAL-DATA-11 flags a start before a dependency ends", () => {
		const data = validData();
		packageAt(data, 1).start = "11-12-2026";
		expect(rulesBroken(data)).toContain("VAL-DATA-11");
	});

	test("VAL-DATA-12 flags a date on a weekend", () => {
		const data = validData();
		packageAt(data, 2).end = "12-12-2026";
		expect(rulesBroken(data)).toContain("VAL-DATA-12");
	});

	test("VAL-DATA-13 flags a color that is not allowed", () => {
		const data = validData();
		data.engineeringObjectives[0] = {
			id: "EO1",
			color: "blue",
			statement: "Engineering objective",
		};
		expect(rulesBroken(data)).toContain("VAL-DATA-13");
	});

	test("VAL-DATA-14 accepts progress from 0 to 100, decimals included", () => {
		for (const progress of [0, 37.5, 100]) {
			const data = validData();
			data.workPackages[0] = { ...packageAt(data, 0), progress };
			expect(rulesBroken(data)).toEqual([]);
		}
	});

	test("VAL-DATA-14 flags progress below 0 or above 100", () => {
		for (const progress of [-1, 100.5]) {
			const data = validData();
			data.workPackages[0] = { ...packageAt(data, 0), progress };
			expect(rulesBroken(data)).toEqual(["VAL-DATA-14"]);
		}
	});
});

describe("workPackageSchema", () => {
	test("requires progress as a number", () => {
		const { progress: _, ...withoutProgress } = workPackage({});
		expect(workPackageSchema.safeParse(withoutProgress).success).toBe(false);
		expect(
			workPackageSchema.safeParse({ ...workPackage({}), progress: "40%" })
				.success,
		).toBe(false);
		expect(workPackageSchema.safeParse(workPackage({})).success).toBe(true);
	});
});

describe("parseDataFile", () => {
	test("reads a top-level list of entries", () => {
		expect(parseDataFile("x.yaml", "- id: A\n- id: B\n")).toEqual([
			{ id: "A" },
			{ id: "B" },
		]);
	});

	test("rejects a wrapper key", () => {
		expect(() => parseDataFile("x.yaml", "objectives:\n  - id: EO1\n")).toThrow(
			DataValidationError,
		);
	});

	test("reports a YAML syntax error with its position", () => {
		try {
			parseDataFile("x.yaml", '- id: A\n  statement: "A."- id: B\n');
			throw new Error("parseDataFile accepted invalid YAML");
		} catch (error) {
			expect(error).toBeInstanceOf(DataValidationError);
			if (!(error instanceof DataValidationError)) return;
			expect(error.issues[0]?.rule).toBe("syntax");
			expect(error.issues[0]?.message).toContain("line 2");
		}
	});

	test("rejects an entry without an id", () => {
		expect(() => parseDataFile("x.yaml", "- name: A\n")).toThrow(
			DataValidationError,
		);
	});

	test("keeps DD-MM-YYYY dates as text", () => {
		expect(parseDataFile("x.yaml", "- id: A\n  start: 07-12-2026\n")).toEqual([
			{ id: "A", start: "07-12-2026" },
		]);
	});
});
