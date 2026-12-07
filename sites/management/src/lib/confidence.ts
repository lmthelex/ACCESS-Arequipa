import type { Confidence } from "./data";

/** The text label of each confidence color, so a badge never relies on color alone. */
export const confidenceLabels: Record<Confidence, string> = {
	green: "High",
	yellow: "Medium",
	red: "Low",
};
