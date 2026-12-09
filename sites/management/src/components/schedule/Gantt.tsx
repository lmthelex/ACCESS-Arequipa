/*
 * The Gantt chart of the Schedule tab, the only React island of the site.
 * It needs React because it responds to the viewer: hovering or focusing a
 * bar shows a tooltip and highlights the bar's dependency arrows, the today
 * marker comes from the viewer's clock rather than from the build, and a
 * work package ID in the URL fragment centres its bar in the timeline frame
 * and highlights its row. Rendering the SVG from that state is simpler than
 * patching it by hand. The row labels beside the chart are static markup in
 * src/pages/management/schedule.astro, so the browser scrolls to them before
 * the island loads.
 *
 * The labels wrap, so the island measures them: it gives every package row
 * the height of the tallest label, then draws each row at the top and height
 * of its label. The server renders rows of the default height, which match
 * the labels until the island runs, because the labels stay on one line
 * until then.
 *
 * The timeline frame and the frame of the scroll bar above it are the only
 * elements of the site that scroll horizontally, and the island keeps the two
 * in step. Measures are in CSS pixels at 16 px per rem and drawn in rem, so
 * the chart follows the font size the reader sets.
 */
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { Timeline } from "../../lib/data";
import {
	centredScrollLeft,
	type GanttPackageRow,
	type GanttRow,
	ganttMeasure,
	rem,
	todayOffset,
} from "../../lib/gantt";

interface Props {
	rows: GanttRow[];
	timeline: Timeline;
	/** The URL of the WBS tab, without fragment, that each bar opens at its row. */
	wbsHref: string;
}

const { rowHeight, axisHeight, dayWidth, fontSize } = ganttMeasure;
const monthRowHeight = axisHeight / 2;
const barInset = 7;
/** Bars keep the height they have on a row of the default height. */
const barHeight = rowHeight - 2 * barInset;
/** Width of the tooltip, and an estimate of its height, in pixels at 16 px per rem. */
const tooltipWidth = 280;
const tooltipHeight = 140;

const barClass = {
	research: "fill-research",
	engineering: "fill-engineering",
};
const spanClass = {
	research: "fill-research/40",
	engineering: "fill-engineering/40",
};

interface Hover {
	row: GanttPackageRow;
	index: number;
}

/** Where a row sits in the drawing: the top of the row and its height. */
interface RowBox {
	top: number;
	height: number;
}

/** The work package ID in the URL fragment, if any. */
function fragmentId(): string {
	return decodeURIComponent(window.location.hash.slice(1));
}

/** The rows at the default height, as the server renders them. */
function uniformBoxes(count: number): RowBox[] {
	return Array.from({ length: count }, (_, index) => ({
		top: axisHeight + index * rowHeight,
		height: rowHeight,
	}));
}

function sameBoxes(first: RowBox[], second: RowBox[]): boolean {
	return (
		first.length === second.length &&
		first.every((box, index) => {
			const other = second[index];
			return (
				other !== undefined &&
				Math.abs(box.top - other.top) < 0.01 &&
				Math.abs(box.height - other.height) < 0.01
			);
		})
	);
}

/**
 * Lets the package labels wrap, gives every package row the height of the
 * tallest one, and returns where each label row sits, in units of the
 * drawing. The height is set in rem, so it follows the font size.
 */
function measureLabels(labels: HTMLElement): RowBox[] {
	const rootSize =
		Number.parseFloat(getComputedStyle(document.documentElement).fontSize) ||
		16;
	const unit = rootSize / 16;
	labels.dataset.measured = "";
	labels.style.setProperty("--gantt-package-row", "auto");
	let tallest = 0;
	for (const row of labels.querySelectorAll<HTMLElement>(
		'[data-gantt-row="package"]',
	)) {
		tallest = Math.max(tallest, row.getBoundingClientRect().height);
	}
	labels.style.setProperty("--gantt-package-row", `${tallest / rootSize}rem`);
	const rowElements = Array.from(
		labels.querySelectorAll<HTMLElement>("[data-gantt-row]"),
	);
	const origin = rowElements[0]?.getBoundingClientRect().top ?? 0;
	return rowElements.map((element) => {
		const box = element.getBoundingClientRect();
		return {
			top: axisHeight + (box.top - origin) / unit,
			height: box.height / unit,
		};
	});
}

export default function Gantt({ rows, timeline, wbsHref }: Props) {
	const markerId = `arrow${useId().replace(/[^\w-]/g, "")}`;
	const root = useRef<HTMLDivElement>(null);
	const frame = useRef<HTMLDivElement>(null);
	const topFrame = useRef<HTMLElement | null>(null);
	const [boxes, setBoxes] = useState<RowBox[]>(() => uniformBoxes(rows.length));
	const [hover, setHover] = useState<Hover | undefined>();
	const [below, setBelow] = useState(true);
	const [scrollLeft, setScrollLeft] = useState(0);
	const [today, setToday] = useState<number | undefined>();
	const [highlight, setHighlight] = useState<string | undefined>();

	const width = timeline.days * dayWidth;
	const box = (index: number): RowBox =>
		boxes[index] ?? {
			top: axisHeight + index * rowHeight,
			height: rowHeight,
		};
	const lastBox = box(rows.length - 1);
	const height = rows.length === 0 ? axisHeight : lastBox.top + lastBox.height;
	const rowTop = (index: number): number => box(index).top;
	const rowBottom = (index: number): number =>
		box(index).top + box(index).height;
	const rowMiddle = (index: number): number =>
		box(index).top + box(index).height / 2;
	const packages = rows.flatMap((row, index) =>
		row.kind === "package" ? [{ row, index }] : [],
	);
	const byId = new Map(packages.map((entry) => [entry.row.id, entry]));
	const firstDay = Math.min(...packages.map((entry) => entry.row.startDay));

	/** CSS pixels per unit of the drawing, which is 1 at the default font size. */
	const scale = (): number => {
		const element = frame.current;
		return element === null ? 1 : element.scrollWidth / width;
	};

	useEffect(() => {
		setToday(todayOffset(timeline.startMs, timeline.days, new Date()));
	}, [timeline.startMs, timeline.days]);

	// Measures the labels before the first paint of the island, and again when
	// their column changes size or the fonts load. A row in the fragment, which
	// the browser scrolled to before the rows grew, is scrolled to again.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the rows only change with the build.
	useLayoutEffect(() => {
		const labels = document.querySelector<HTMLElement>("[data-gantt-labels]");
		if (labels === null) return;
		let request = 0;
		const measure = (): void => {
			const next = measureLabels(labels);
			if (next.length !== rows.length) return;
			setBoxes((previous) => (sameBoxes(previous, next) ? previous : next));
		};
		measure();
		const id = fragmentId();
		if (id !== "" && rows.some((row) => row.id === id)) {
			document
				.getElementById(id)
				?.scrollIntoView({ block: "start", behavior: "instant" });
		}
		const later = (): void => {
			cancelAnimationFrame(request);
			request = requestAnimationFrame(measure);
		};
		const observer = new ResizeObserver(later);
		observer.observe(labels);
		document.fonts?.ready.then(later);
		return () => {
			observer.disconnect();
			cancelAnimationFrame(request);
		};
	}, []);

	// The scroll bar above the timeline moves the timeline, and the timeline
	// moves it back in its onScroll handler.
	useEffect(() => {
		const element = frame.current;
		const top = document.querySelector<HTMLElement>("[data-gantt-top-scroll]");
		if (element === null || top === null) return;
		topFrame.current = top;
		top.scrollLeft = element.scrollLeft;
		const follow = (): void => {
			if (element.scrollLeft !== top.scrollLeft) {
				element.scrollLeft = top.scrollLeft;
			}
		};
		top.addEventListener("scroll", follow, { passive: true });
		return () => top.removeEventListener("scroll", follow);
	}, []);

	// A work package in the fragment centres its bar and highlights its row.
	// Without one, the frame opens a week before the first package.
	// biome-ignore lint/correctness/useExhaustiveDependencies: scale reads the frame, which changes with no render.
	useEffect(() => {
		const element = frame.current;
		if (element === null) return;
		const follow = (): void => {
			const id = fragmentId();
			const entry = byId.get(id);
			setHighlight(entry === undefined ? undefined : id);
			const ratio = scale();
			if (entry === undefined) {
				if (Number.isFinite(firstDay) && id === "") {
					element.scrollLeft = Math.max(0, (firstDay - 7) * dayWidth) * ratio;
				}
				return;
			}
			element.scrollLeft = centredScrollLeft(
				entry.row.startDay * dayWidth * ratio,
				entry.row.endDay * dayWidth * ratio,
				element.clientWidth,
				element.scrollWidth,
			);
		};
		follow();
		window.addEventListener("hashchange", follow);
		return () => window.removeEventListener("hashchange", follow);
	}, [firstDay]);

	const show = (entry: Hover): void => {
		const element = root.current;
		if (element !== null) {
			const available = element.clientHeight / scale();
			setBelow(
				rowBottom(entry.index) + tooltipHeight <= available ||
					rowTop(entry.index) < tooltipHeight,
			);
		}
		setHover(entry);
	};

	const arrows = packages.flatMap(({ row, index }) =>
		row.depends_on.flatMap((dependency) => {
			const source = byId.get(dependency);
			if (source === undefined) return [];
			const fromX = source.row.endDay * dayWidth;
			const fromY = rowMiddle(source.index);
			const toX = row.startDay * dayWidth;
			const toY = rowMiddle(index);
			const turnX = fromX + Math.min(5, (toX - fromX) / 2);
			const active =
				hover !== undefined &&
				(hover.row.id === row.id || hover.row.id === source.row.id);
			return [
				{
					key: `${source.row.id}-${row.id}`,
					path: `M ${fromX} ${fromY} H ${turnX} V ${toY} H ${toX - 1}`,
					active,
				},
			];
		}),
	);

	return (
		<div ref={root} className="relative">
			<div
				ref={frame}
				data-scroll-frame
				data-gantt-frame
				className="overflow-x-auto overflow-y-hidden"
				onScroll={(event) => {
					const left = event.currentTarget.scrollLeft;
					setScrollLeft(left);
					const top = topFrame.current;
					if (top !== null && top.scrollLeft !== left) top.scrollLeft = left;
				}}
			>
				<svg
					viewBox={`0 0 ${width} ${height}`}
					style={{ width: rem(width), height: rem(height) }}
					className="block"
					role="img"
					aria-labelledby={`${markerId}-title`}
				>
					<title id={`${markerId}-title`}>
						{`Schedule from ${timeline.startLabel} to ${timeline.endLabel}`}
					</title>
					<defs>
						<marker
							id={markerId}
							viewBox="0 0 6 6"
							refX="5"
							refY="3"
							markerWidth="5"
							markerHeight="5"
							orient="auto"
						>
							<path d="M 0 0 L 6 3 L 0 6 z" className="fill-ink-soft" />
						</marker>
					</defs>

					{timeline.weekendDays.map((day) => (
						<rect
							key={`weekend-${day}`}
							x={day * dayWidth}
							y={monthRowHeight}
							width={dayWidth}
							height={height - monthRowHeight}
							className="fill-rule/50"
						/>
					))}

					{rows.map((row, index) =>
						row.kind === "package" ? null : (
							<rect
								key={`band-${row.kind}-${row.id}`}
								x={0}
								y={rowTop(index)}
								width={width}
								height={box(index).height}
								className={
									row.kind === "branch" ? "fill-rule/60" : "fill-rule/25"
								}
							/>
						),
					)}

					{rows.map((row, index) =>
						row.kind === "package" && row.id === highlight ? (
							<rect
								key="highlight"
								x={0}
								y={rowTop(index)}
								width={width}
								height={box(index).height}
								className="fill-brand-soft/40"
							/>
						) : null,
					)}

					{rows.map((row, index) => (
						<line
							key={`rule-${row.kind}-${row.id}`}
							x1={0}
							x2={width}
							y1={rowBottom(index)}
							y2={rowBottom(index)}
							strokeWidth={0.5}
							className="stroke-rule"
						/>
					))}

					{timeline.weeks.map((week) => (
						<g key={`week-${week.startDay}`}>
							<line
								x1={week.startDay * dayWidth}
								x2={week.startDay * dayWidth}
								y1={monthRowHeight}
								y2={height}
								strokeWidth={0.5}
								className="stroke-rule"
							/>
							<text
								x={week.startDay * dayWidth + 3}
								y={axisHeight - 6}
								fontSize={fontSize}
								className="fill-ink-muted"
							>
								{week.label}
							</text>
						</g>
					))}

					{timeline.months.map((month) => (
						<g key={`month-${month.label}`}>
							<line
								x1={month.startDay * dayWidth}
								x2={month.startDay * dayWidth}
								y1={0}
								y2={height}
								strokeWidth={1}
								className="stroke-table"
							/>
							{/* A month too short for its name stays unlabelled. */}
							{month.days * dayWidth >=
								month.label.length * fontSize * 0.55 + 8 && (
								<text
									x={month.startDay * dayWidth + 4}
									y={monthRowHeight - 6}
									fontSize={fontSize}
									className="fill-ink font-bold"
								>
									{month.label}
								</text>
							)}
						</g>
					))}

					<line
						x1={0}
						x2={width}
						y1={axisHeight}
						y2={axisHeight}
						strokeWidth={1.5}
						className="stroke-table"
					/>

					{rows.map((row, index) =>
						row.kind === "objective" &&
						row.startDay !== undefined &&
						row.endDay !== undefined ? (
							<rect
								key={`span-${row.id}`}
								x={row.startDay * dayWidth}
								y={rowMiddle(index) - 3}
								width={(row.endDay - row.startDay) * dayWidth}
								height={6}
								rx={3}
								className={spanClass[row.branch]}
							/>
						) : null,
					)}

					{arrows.map((arrow) => (
						<path
							key={arrow.key}
							d={arrow.path}
							fill="none"
							strokeWidth={arrow.active ? 1.5 : 1}
							className={arrow.active ? "stroke-ink" : "stroke-ink-soft/50"}
							markerEnd={`url(#${markerId})`}
						/>
					))}

					{packages.map(({ row, index }) => (
						<a
							key={row.id}
							href={`${wbsHref}#${encodeURIComponent(row.id)}`}
							aria-label={`${row.id}, ${row.startLabel} to ${row.endLabel}, in the WBS`}
							className="outline-none"
							onMouseEnter={() => show({ row, index })}
							onMouseLeave={() => setHover(undefined)}
							onFocus={() => show({ row, index })}
							onBlur={() => setHover(undefined)}
						>
							<rect
								x={row.startDay * dayWidth}
								y={rowMiddle(index) - barHeight / 2}
								width={(row.endDay - row.startDay) * dayWidth}
								height={barHeight}
								rx={3}
								className={`${barClass[row.branch]} cursor-pointer ${
									hover?.row.id === row.id || highlight === row.id
										? "stroke-ink"
										: ""
								}`}
								strokeWidth={2}
							/>
						</a>
					))}

					{/* The legend above the chart names this line, so it needs no text of its own. */}
					{today !== undefined && (
						<line
							x1={(today + 0.5) * dayWidth}
							x2={(today + 0.5) * dayWidth}
							y1={monthRowHeight}
							y2={height}
							strokeWidth={2}
							className="stroke-brand"
						/>
					)}
				</svg>
			</div>

			{hover !== undefined && (
				<div
					role="tooltip"
					className="pointer-events-none absolute z-10 rounded-md border border-table bg-page px-3 py-2 text-small text-ink shadow-md"
					style={{
						width: rem(tooltipWidth),
						left: `clamp(0px, calc(${rem(hover.row.startDay * dayWidth)} - ${scrollLeft}px), calc(100% - ${rem(tooltipWidth)}))`,
						top: below
							? rem(rowBottom(hover.index) + 2)
							: rem(rowTop(hover.index) - 2),
						transform: below ? undefined : "translateY(-100%)",
					}}
				>
					<p className="m-0 font-bold text-row-label">{hover.row.id}</p>
					<p className="m-0">{hover.row.package}</p>
					<p className="m-0 text-ink-muted">
						{`${hover.row.startLabel} to ${hover.row.endLabel}, ${hover.row.workingDays} working days`}
					</p>
					<p className="m-0 text-ink-muted">{`${hover.row.confidence} confidence`}</p>
					<p className="m-0 text-ink-muted">{hover.row.dependencies}</p>
				</div>
			)}
		</div>
	);
}
