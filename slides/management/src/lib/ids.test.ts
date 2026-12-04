import { describe, expect, test } from "bun:test";
import { sortById } from "./ids";

const ids = (values: string[]) => values.map((id) => ({ id }));

describe("sortById", () => {
	test("puts research work packages before engineering ones", () => {
		expect(
			sortById(ids(["WP-E1.1", "WP-R2.1.1", "WP-R1.1.2", "WP-R1.1.1"])).map(
				(entry) => entry.id,
			),
		).toEqual(["WP-R1.1.1", "WP-R1.1.2", "WP-R2.1.1", "WP-E1.1"]);
	});

	test("compares the numbers in an ID as numbers", () => {
		expect(
			sortById(ids(["RO1.10", "RO1.9", "RO2.1"])).map((entry) => entry.id),
		).toEqual(["RO1.9", "RO1.10", "RO2.1"]);
	});
});
