import { describe, expect, test } from "bun:test";
import type { ObjectiveView, WorkPackageView } from "./data";
import { centredScrollLeft, ganttRows, todayOffset } from "./gantt";

const start = Date.UTC(2026, 11, 7);

describe("todayOffset", () => {
	test("counts the days from the start of the timeline", () => {
		expect(todayOffset(start, 147, new Date(2026, 11, 7, 15))).toBe(0);
		expect(todayOffset(start, 147, new Date(2026, 11, 21, 9))).toBe(14);
	});

	test("hides the marker outside the timeline", () => {
		expect(todayOffset(start, 147, new Date(2026, 11, 4))).toBeUndefined();
		expect(todayOffset(start, 147, new Date(2027, 4, 3))).toBeUndefined();
	});
});

function workPackage(
	id: string,
	objective: ObjectiveView,
	startDay: number,
	endDay: number,
	depends_on: string[] = [],
): WorkPackageView {
	return {
		id,
		objective: objective.id,
		color: "green",
		package: `Package ${id}`,
		start: "07-12-2026",
		end: "11-12-2026",
		deliverable: "A report",
		progress: 0,
		depends_on,
		branch: objective.branch,
		parent: { id: objective.id, statement: objective.statement },
		startLabel: "7 Dec",
		endLabel: "11 Dec",
		startDay,
		endDay,
		workingDays: 5,
	};
}

function objective(
	id: string,
	branch: ObjectiveView["branch"],
	parentId: string,
): ObjectiveView {
	return {
		id,
		statement: `Objective ${id}`,
		color: "yellow",
		branch,
		parent: { id: parentId, statement: "Parent" },
		workPackages: [],
	};
}

describe("ganttRows", () => {
	const research = objective("RO1.1", "research", "RQ1");
	research.workPackages = [
		workPackage("WP-R1.1.1", research, 7, 14),
		workPackage("WP-R1.1.2", research, 0, 5, ["WP-R1.1.1"]),
	];
	const engineering = objective("EO1", "engineering", "GO");
	const rows = ganttRows([research], [engineering]);

	test("opens each branch with a heading row, research first", () => {
		expect(rows.map((row) => `${row.kind}:${row.id}`)).toEqual([
			"branch:research",
			"objective:RO1.1",
			"package:WP-R1.1.1",
			"package:WP-R1.1.2",
			"branch:engineering",
			"objective:EO1",
		]);
	});

	test("spans an objective over all of its work packages", () => {
		const row = rows[1];
		expect(row?.kind === "objective" && [row.startDay, row.endDay]).toEqual([
			0, 14,
		]);
	});

	test("leaves the span of an objective without work packages empty", () => {
		const row = rows[5];
		expect(row?.kind === "objective" && [row.startDay, row.endDay]).toEqual([
			undefined,
			undefined,
		]);
	});

	test("names the parent and the dependencies", () => {
		const objectiveRow = rows[1];
		const packageRow = rows[3];
		const engineeringRow = rows[5];
		expect(objectiveRow?.kind === "objective" && objectiveRow.parentLabel).toBe(
			"Answers RQ1",
		);
		expect(
			engineeringRow?.kind === "objective" && engineeringRow.parentLabel,
		).toBe("Serves GO");
		expect(packageRow?.kind === "package" && packageRow.dependencies).toBe(
			"Depends on WP-R1.1.1",
		);
		expect(rows[2]?.kind === "package" && rows[2].dependencies).toBe(
			"No dependencies",
		);
	});
});

describe("centredScrollLeft", () => {
	test("centres the bar in the frame", () => {
		expect(centredScrollLeft(400, 600, 200, 2000)).toBe(400);
	});

	test("stays at the start when the bar is near it", () => {
		expect(centredScrollLeft(0, 40, 400, 2000)).toBe(0);
	});

	test("stops at the end the frame can scroll to", () => {
		expect(centredScrollLeft(1900, 2000, 400, 2000)).toBe(1600);
	});

	test("does not scroll when the content fits in the frame", () => {
		expect(centredScrollLeft(100, 200, 800, 600)).toBe(0);
	});
});
