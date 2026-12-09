/**
 * The tv function of tailwind-variants, told about the text sizes and the
 * radius of global.css. Without them, tailwind-merge reads a class such as
 * text-body as a colour, keeps it next to the text-sm of a component, and the
 * smaller size can win. Every variants file of starwind imports tv from here.
 */
import { createTV } from "tailwind-variants";

export const tv = createTV({
	twMergeConfig: {
		extend: {
			theme: {
				text: [
					"display",
					"title",
					"subtitle",
					"header",
					"label",
					"body",
					"small",
				],
				radius: ["box"],
			},
		},
	},
});
