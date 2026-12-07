/**
 * Date and working-day calculations. Dates in the data files are written as
 * DD-MM-YYYY and represent whole days, so they are handled as UTC midnights.
 */

const datePattern = /^(\d{2})-(\d{2})-(\d{4})$/;
const dayMs = 24 * 60 * 60 * 1000;

const monthNames = [
	"January",
	"February",
	"March",
	"April",
	"May",
	"June",
	"July",
	"August",
	"September",
	"October",
	"November",
	"December",
] as const;

/** Parses a DD-MM-YYYY date. Returns undefined for any text that is not a real calendar date. */
export function parseDate(text: string): Date | undefined {
	const match = datePattern.exec(text);
	if (!match) return undefined;
	const day = Number(match[1]);
	const month = Number(match[2]);
	const year = Number(match[3]);
	const date = new Date(Date.UTC(year, month - 1, day));
	// Date.UTC rolls 31-02 over into March, so the parts must survive the round trip.
	if (
		date.getUTCFullYear() !== year ||
		date.getUTCMonth() !== month - 1 ||
		date.getUTCDate() !== day
	) {
		return undefined;
	}
	return date;
}

/** Parses a DD-MM-YYYY date that the schemas already checked. */
export function requireDate(text: string): Date {
	const date = parseDate(text);
	if (!date) throw new Error(`${text} is not a date written as DD-MM-YYYY`);
	return date;
}

export function formatDate(date: Date): string {
	const day = String(date.getUTCDate()).padStart(2, "0");
	const month = String(date.getUTCMonth() + 1).padStart(2, "0");
	return `${day}-${month}-${date.getUTCFullYear()}`;
}

/** Work happens Monday to Friday, as data_files.md states. */
export function isWorkingDay(date: Date): boolean {
	const weekday = date.getUTCDay();
	return weekday !== 0 && weekday !== 6;
}

export function addDays(date: Date, days: number): Date {
	return new Date(date.getTime() + days * dayMs);
}

/** Whole days from one date to another. */
export function daysBetween(from: Date, to: Date): number {
	return Math.round((to.getTime() - from.getTime()) / dayMs);
}

/** Working days from start to end, both included. */
export function countWorkingDays(start: Date, end: Date): number {
	let count = 0;
	for (let day = start; day <= end; day = addDays(day, 1)) {
		if (isWorkingDay(day)) count += 1;
	}
	return count;
}

export function mondayOnOrBefore(date: Date): Date {
	const weekday = date.getUTCDay();
	return addDays(date, -((weekday + 6) % 7));
}

export function monthName(date: Date): string {
	return `${monthNames[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

/** Today as a UTC midnight, so it compares with the dates of the plan. */
export function todayUtc(now: Date = new Date()): Date {
	return new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
}
