/*
 * The Gantt chart of the Schedule tab, the only React island of the site.
 * It needs React because it responds to the viewer: hovering or focusing a
 * bar shows a tooltip and highlights the bar's dependency arrows, the today
 * marker comes from the viewer's clock rather than from the build, and the
 * panel scrolls to the first package of its slide. Rendering the SVG from
 * that state is simpler than patching it by hand. The labels beside the
 * chart are static markup in src/pages/schedule.astro, so they stay in view
 * while the chart panel scrolls.
 */
import { useEffect, useId, useRef, useState } from "react";
import type { Timeline } from "../../lib/data";
import {
	type GanttPackageRow,
	type GanttRow,
	ganttMeasure,
	todayOffset,
} from "../../lib/gantt";

interface Props {
	rows: GanttRow[];
	timeline: Timeline;
}

const { rowHeight, axisHeight, dayWidth } = ganttMeasure;
const monthRowHeight = axisHeight / 2;
const barInset = 4;
const fontSize = 9.8;
/** Width of the tooltip, and an estimate of its height, in PDF points. */
const tooltipWidth = 250;
const tooltipHeight = 100;

/** Converts PDF points into a CSS length on the scaled canvas. */
const pt = (value: number): string => `calc(${value} * var(--pt))`;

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

export default function Gantt({ rows, timeline }: Props) {
	const markerId = `arrow${useId().replace(/[^\w-]/g, "")}`;
	const root = useRef<HTMLDivElement>(null);
	const panel = useRef<HTMLDivElement>(null);
	const [hover, setHover] = useState<Hover | undefined>();
	const [below, setBelow] = useState(true);
	const [scrollLeft, setScrollLeft] = useState(0);
	const [today, setToday] = useState<number | undefined>();

	const width = timeline.days * dayWidth;
	const height = axisHeight + rows.length * rowHeight;
	const rowTop = (index: number) => axisHeight + index * rowHeight;
	const packages = rows.flatMap((row, index) =>
		row.kind === "package" ? [{ row, index }] : [],
	);
	const byId = new Map(packages.map((entry) => [entry.row.id, entry]));
	const firstDay = Math.min(...packages.map((entry) => entry.row.startDay));

	useEffect(() => {
		setToday(todayOffset(timeline.startMs, timeline.days, new Date()));
	}, [timeline.startMs, timeline.days]);

	// Opens the panel a week before the first package of the slide.
	useEffect(() => {
		const element = panel.current;
		if (element === null || !Number.isFinite(firstDay)) return;
		const pixelsPerPoint = element.scrollWidth / width;
		element.scrollLeft =
			Math.max(0, (firstDay - 7) * dayWidth) * pixelsPerPoint;
	}, [firstDay, width]);

	const show = (entry: Hover): void => {
		const element = root.current;
		const chart = panel.current;
		if (element !== null && chart !== null) {
			const pixelsPerPoint = chart.scrollWidth / width;
			const available = element.clientHeight / pixelsPerPoint;
			setBelow(
				rowTop(entry.index) + rowHeight + tooltipHeight <= available ||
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
			const fromY = rowTop(source.index) + rowHeight / 2;
			const toX = row.startDay * dayWidth;
			const toY = rowTop(index) + rowHeight / 2;
			const turnX = fromX + Math.min(4, (toX - fromX) / 2);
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
		<div ref={root} className="relative h-full">
			<div
				ref={panel}
				data-scroll-panel
				className="overflow-x-auto overflow-y-hidden"
				onScroll={(event) => setScrollLeft(event.currentTarget.scrollLeft)}
			>
				<svg
					viewBox={`0 0 ${width} ${height}`}
					style={{ width: pt(width), height: pt(height) }}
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
						row.kind === "objective" ? (
							<rect
								key={`band-${row.id}`}
								x={0}
								y={rowTop(index)}
								width={width}
								height={rowHeight}
								className="fill-rule/30"
							/>
						) : null,
					)}

					{rows.map((row, index) => (
						<line
							key={`rule-${row.kind}-${row.id}`}
							x1={0}
							x2={width}
							y1={rowTop(index + 1)}
							y2={rowTop(index + 1)}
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
								x={week.startDay * dayWidth + 2}
								y={axisHeight - 4}
								fontSize={fontSize}
								className="fill-heading"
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
								month.label.length * fontSize * 0.55 + 6 && (
								<text
									x={month.startDay * dayWidth + 3}
									y={monthRowHeight - 4}
									fontSize={fontSize}
									className="fill-heading font-bold"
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
						strokeWidth={1}
						className="stroke-table"
					/>

					{rows.map((row, index) =>
						row.kind === "objective" &&
						row.startDay !== undefined &&
						row.endDay !== undefined ? (
							<rect
								key={`span-${row.id}`}
								x={row.startDay * dayWidth}
								y={rowTop(index) + rowHeight / 2 - 2}
								width={(row.endDay - row.startDay) * dayWidth}
								height={4}
								rx={2}
								className={spanClass[row.branch]}
							/>
						) : null,
					)}

					{arrows.map((arrow) => (
						<path
							key={arrow.key}
							d={arrow.path}
							fill="none"
							strokeWidth={arrow.active ? 1.25 : 0.75}
							className={arrow.active ? "stroke-ink" : "stroke-ink-soft/60"}
							markerEnd={`url(#${markerId})`}
						/>
					))}

					{packages.map(({ row, index }) => (
						// biome-ignore lint/a11y/useSemanticElements: an SVG shape cannot be an HTML button, and focusing the bar shows its details.
						<rect
							key={row.id}
							x={row.startDay * dayWidth}
							y={rowTop(index) + barInset}
							width={(row.endDay - row.startDay) * dayWidth}
							height={rowHeight - 2 * barInset}
							rx={2}
							tabIndex={0}
							role="button"
							aria-label={`${row.id}, ${row.startLabel} to ${row.endLabel}`}
							className={`${barClass[row.branch]} cursor-default outline-none ${
								hover?.row.id === row.id ? "stroke-ink" : ""
							}`}
							strokeWidth={1}
							onMouseEnter={() => show({ row, index })}
							onMouseLeave={() => setHover(undefined)}
							onFocus={() => show({ row, index })}
							onBlur={() => setHover(undefined)}
						/>
					))}

					{/* The legend under the chart names this line, so it needs no text of its own. */}
					{today !== undefined && (
						<line
							x1={(today + 0.5) * dayWidth}
							x2={(today + 0.5) * dayWidth}
							y1={monthRowHeight}
							y2={height}
							strokeWidth={1.5}
							className="stroke-brand"
						/>
					)}
				</svg>
			</div>

			{hover !== undefined && (
				<div
					role="tooltip"
					className="pointer-events-none absolute z-10 border-(length:--line) border-table bg-page px-6 py-4 text-small leading-[1.3] text-ink"
					style={{
						width: pt(tooltipWidth),
						left: `clamp(0px, calc(${hover.row.startDay * dayWidth} * var(--pt) - ${scrollLeft}px), calc(100% - ${pt(tooltipWidth)}))`,
						top: below
							? pt(rowTop(hover.index) + rowHeight + 2)
							: pt(rowTop(hover.index) - 2),
						transform: below ? undefined : "translateY(-100%)",
					}}
				>
					<p className="m-0 text-label font-bold text-row-label">
						{hover.row.id}
					</p>
					<p className="m-0">{hover.row.package}</p>
					<p className="m-0 text-heading">
						{`${hover.row.startLabel} to ${hover.row.endLabel}, ${hover.row.workingDays} working days`}
					</p>
					<p className="m-0 text-heading">{`${hover.row.confidence} confidence`}</p>
					<p className="m-0 text-heading">{hover.row.dependencies}</p>
				</div>
			)}
		</div>
	);
}
