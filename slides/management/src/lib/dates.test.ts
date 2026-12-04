import { describe, expect, test } from "bun:test";
import {
	countWorkingDays,
	daysBetween,
	formatDate,
	isWorkingDay,
	mondayOnOrBefore,
	parseDate,
	requireDate,
	todayUtc,
} from "./dates";

describe("parseDate", () => {
	test("reads DD-MM-YYYY", () => {
		expect(parseDate("07-12-2026")?.toISOString()).toBe(
			"2026-12-07T00:00:00.000Z",
		);
	});

	test("rejects other formats", () => {
		expect(parseDate("2026-12-07")).toBeUndefined();
		expect(parseDate("7-12-2026")).toBeUndefined();
	});

	test("rejects dates that do not exist", () => {
		expect(parseDate("31-02-2027")).toBeUndefined();
		expect(parseDate("29-02-2027")).toBeUndefined();
		expect(parseDate("29-02-2028")).toBeDefined();
	});
});

describe("working days", () => {
	test("Monday to Friday are working days", () => {
		expect(isWorkingDay(requireDate("07-12-2026"))).toBe(true);
		expect(isWorkingDay(requireDate("11-12-2026"))).toBe(true);
	});

	test("Saturday and Sunday are not", () => {
		expect(isWorkingDay(requireDate("12-12-2026"))).toBe(false);
		expect(isWorkingDay(requireDate("13-12-2026"))).toBe(false);
	});

	test("counts working days with both ends included", () => {
		expect(
			countWorkingDays(requireDate("07-12-2026"), requireDate("18-12-2026")),
		).toBe(10);
		expect(
			countWorkingDays(requireDate("14-01-2027"), requireDate("20-01-2027")),
		).toBe(5);
	});
});

describe("calendar helpers", () => {
	test("formats as DD-MM-YYYY", () => {
		expect(formatDate(requireDate("01-01-2027"))).toBe("01-01-2027");
	});

	test("finds the Monday of a week", () => {
		expect(formatDate(mondayOnOrBefore(requireDate("13-12-2026")))).toBe(
			"07-12-2026",
		);
		expect(formatDate(mondayOnOrBefore(requireDate("07-12-2026")))).toBe(
			"07-12-2026",
		);
	});

	test("counts days between dates", () => {
		expect(
			daysBetween(requireDate("07-12-2026"), requireDate("01-01-2027")),
		).toBe(25);
	});

	test("today is a UTC midnight", () => {
		expect(todayUtc(new Date(2026, 11, 4, 15, 30)).toISOString()).toBe(
			"2026-12-04T00:00:00.000Z",
		);
	});
});
