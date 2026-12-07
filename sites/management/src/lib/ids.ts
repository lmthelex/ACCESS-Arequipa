/**
 * Astro's content store does not keep the order of entries in a file, so the
 * grouping that data_files.md describes is rebuilt from the IDs. Research comes
 * before engineering, and the numbers in an ID compare as numbers, so RO1.10
 * comes after RO1.9.
 */

function sortKey(id: string): number[] {
	const branch = /^(WP-)?E/.test(id) ? 1 : 0;
	const numbers = (id.match(/\d+/g) ?? []).map(Number);
	return [branch, ...numbers];
}

export function compareIds(a: string, b: string): number {
	const keyA = sortKey(a);
	const keyB = sortKey(b);
	for (let index = 0; index < Math.max(keyA.length, keyB.length); index += 1) {
		const difference = (keyA[index] ?? -1) - (keyB[index] ?? -1);
		if (difference !== 0) return difference;
	}
	return a.localeCompare(b);
}

export function sortById<Entry extends { id: string }>(
	entries: readonly Entry[],
): Entry[] {
	return [...entries].sort((a, b) => compareIds(a.id, b.id));
}
