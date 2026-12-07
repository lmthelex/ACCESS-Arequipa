/**
 * The slide canvas, defined once. Its size comes from SLIDE_RESOLUTION in the
 * .env file at the repository root, checked in astro.config.mjs. Every other
 * size derives from it through the --pt unit in src/styles/global.css.
 */
export const canvasWidth: number = import.meta.env.SLIDE_WIDTH;
export const canvasHeight: number = import.meta.env.SLIDE_HEIGHT;

/** Width of the PDF page the design comes from, in points. */
export const pdfPageWidth = 720;

/** One PDF point, in canvas pixels. */
export const pt = canvasWidth / pdfPageWidth;
