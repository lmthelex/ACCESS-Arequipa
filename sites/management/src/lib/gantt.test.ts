import { describe, expect, test } from "bun:test";
import { todayOffset } from "./gantt";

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
