import { useEffect, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import type { ChartData, Point } from "./trend-data";

const height = 280;
const margin = { top: 16, right: 16, bottom: 30, left: 56 };
const day = 86400000;
// Longer stretches without a value break the line. Nothing is drawn in between.
export const GAP_DAYS = 28;

const time = (date: string) => Date.parse(date + "T00:00:00Z");
const dayText = (date: string, options: Intl.DateTimeFormatOptions) =>
  new Date(time(date)).toLocaleDateString("en-US", { timeZone: "UTC", ...options });
export const longDate = (date: string) => dayText(date, { year: "numeric", month: "short", day: "numeric" });

function ticks(low: number, high: number, whole: boolean) {
  const rough = (high - low) / 4 || 1;
  const scale = 10 ** Math.floor(Math.log10(rough));
  let step = [1, 2, 5, 10].map(factor => factor * scale).find(size => size >= rough) ?? rough;
  if (whole) step = Math.max(1, Math.round(step));
  const result = [];
  for (let value = Math.floor(low / step) * step; value < high + step; value += step) result.push(Number(value.toFixed(6)));
  return result;
}

export function domain(charts: ChartData[]): [number, number] {
  const values = charts.flatMap(chart => chart.points.map(point => point.value));
  const low = Math.min(...values);
  const high = Math.max(...values);
  if (charts.some(chart => chart.bar)) return [0, high || 1];
  const space = (high - low) * .08 || Math.abs(high) * .05 || 1;
  return [Math.max(0, low - space), high + space];
}

function Mark({ shape, x, y, hollow, size = 4.5 }: { shape: number; x: number; y: number; hollow?: boolean; size?: number }) {
  const props = { className: `mark series-${shape}${hollow ? " hollow" : ""}` };
  if (shape === 1) return <rect {...props} x={x - size} y={y - size} width={size * 2} height={size * 2} />;
  if (shape === 2) return <path {...props} d={`M${x} ${y - size * 1.25}L${x + size * 1.2} ${y + size}H${x - size * 1.2}Z`} />;
  return <circle {...props} cx={x} cy={y} r={size} />;
}

export function pointLabel(chart: ChartData, point: Point) {
  const records = point.contributors.length;
  return [point.span ? `${longDate(point.span.first)} to ${longDate(point.span.last)}` : longDate(point.on),
    `${chart.series.length > 1 ? chart.series[point.series] + " " : ""}${point.shown}`, point.note,
    records > 1 ? `${records} records` : null].filter(Boolean).join(", ");
}

export function Chart({ data, first, last, limits, chosen, choose }: {
  data: ChartData; first: string; last: string; limits?: [number, number]; chosen?: string; choose: (point: Point) => void;
}) {
  const frame = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  const [current, setCurrent] = useState<string>();
  const [shown, setShown] = useState(false);
  useEffect(() => {
    if (!frame.current || typeof ResizeObserver === "undefined") return;
    // A hidden page measures zero. Keep the last usable width.
    const observer = new ResizeObserver(([entry]) => { if (entry.contentRect.width) setWidth(entry.contentRect.width); });
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, []);

  const [low, high] = limits ?? domain([data]);
  const scale = ticks(low, high, Boolean(data.whole));
  const bottom = data.bar ? 0 : Math.max(0, scale[0]);
  const top = scale[scale.length - 1];
  const start = time(first);
  const days = Math.max(1, (time(last) - start) / day);
  const inner = width - margin.left - margin.right;
  const base = height - margin.bottom;
  const pad = data.bar ? Math.min(14, inner / (days + 1) / 2 + 2) : 8;
  const x = (point: Point) => {
    const middle = point.span ? (time(point.span.first) + time(point.span.last)) / 2 : time(point.on);
    return margin.left + pad + (middle - start) / day / days * (inner - pad * 2);
  };
  const y = (value: number) => base - (value - bottom) / (top - bottom || 1) * (base - margin.top);
  const slot = (inner - pad * 2) / days * (data.points.some(point => point.span) ? 7 : 1);
  const bar = Math.min(24, Math.max(2, slot - 2));

  // Arrow keys follow dates, then series, so the whole chart is one Tab stop.
  const ordered = [...data.points].sort((a, b) => a.on.localeCompare(b.on) || a.series - b.series || a.value - b.value);
  const active = ordered.find(point => point.key === current) ?? ordered.find(point => point.key === chosen) ?? ordered[ordered.length - 1];
  const together = ordered.filter(point => point.on === active.on);

  function move(event: KeyboardEvent, index: number) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      choose(ordered[index]);
      return;
    }
    if (event.key === "Escape" && shown) {
      event.stopPropagation();
      setShown(false);
      return;
    }
    const next = { ArrowRight: index + 1, ArrowUp: index + 1, ArrowLeft: index - 1, ArrowDown: index - 1,
      Home: 0, End: ordered.length - 1, PageUp: index - 10, PageDown: index + 10 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const target = ordered[Math.max(0, Math.min(ordered.length - 1, next))];
    setCurrent(target.key);
    setShown(true);
    frame.current?.querySelector<SVGGElement>(`[data-point="${target.key}"]`)?.focus();
  }

  function nearest(event: MouseEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const across = (event.clientX - box.left) * width / box.width;
    const down = (event.clientY - box.top) * height / box.height;
    const distance = (point: Point) => Math.hypot(x(point) - across, data.bar ? 0 : (y(point.value) - down) * .35);
    return ordered.reduce((best, point) => distance(point) < distance(best) ? point : best);
  }

  const months = [];
  const span = days / 30;
  const step = span > 48 ? 12 : span > 20 ? 6 : span > 8 ? (width < 520 ? 3 : 2) : 1;
  if (days > 70) {
    const cursor = new Date(start);
    cursor.setUTCDate(1);
    cursor.setUTCMonth(cursor.getUTCMonth() + 1);
    while (cursor.getTime() <= time(last)) {
      if (cursor.getUTCMonth() % step === 0) months.push(cursor.toISOString().slice(0, 10));
      cursor.setUTCMonth(cursor.getUTCMonth() + 1);
    }
  } else {
    const every = Math.max(1, Math.ceil(days / (width < 520 ? 3 : 6)));
    for (let offset = 0; offset <= days; offset += every) months.push(new Date(start + offset * day).toISOString().slice(0, 10));
  }
  const place = (date: string) => margin.left + pad + (time(date) - start) / day / days * (inner - pad * 2);
  const compact = top >= 10000;
  const tick = (value: number) => compact ? `${Number((value / 1000).toFixed(1))}K` : value.toLocaleString("en-US");
  const left = x(active);

  return <figure className="chart">
    <figcaption>{data.title} · {data.unit}</figcaption>
    {data.series.length > 1 && <ul className="legend">{data.series.map((name, index) => <li key={name}>
      <svg width="26" height="14" aria-hidden="true"><path className={`line series-${index}`} d="M0 7H26" />
        <Mark shape={index} x={13} y={7} /></svg>{name}</li>)}</ul>}
    <div className="plot" ref={frame} onPointerLeave={() => setShown(false)}
      onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setShown(false); }}>
      <svg viewBox={`0 0 ${width} ${height}`} width="100%" height={height} role="group"
        aria-label={`${data.title}, ${data.unit}. ${ordered.length} ${ordered.length === 1 ? "point" : "points"}. Use the arrow keys to move and Enter to open.`}
        onPointerMove={event => { setCurrent(nearest(event).key); setShown(true); }}
        onClick={event => {
          // A click between marks picks the nearest one.
          const direct = (event.target as Element).closest("[data-point]")?.getAttribute("data-point");
          const point = ordered.find(item => item.key === direct) ?? nearest(event);
          setCurrent(point.key);
          frame.current?.querySelector<SVGGElement>(`[data-point="${point.key}"]`)?.focus();
          choose(point);
        }}>
        <g aria-hidden="true">
          {scale.filter(value => value >= bottom).map(value => <g key={value}>
            <path className="grid" d={`M${margin.left} ${y(value)}H${width - margin.right}`} />
            <text x={margin.left - 8} y={y(value) + 4} textAnchor="end">{tick(value)}</text>
          </g>)}
          {months.map(date => <text key={date} x={place(date)} y={height - 8} textAnchor={place(date) > width - 40 ? "end" : "middle"}>
            {days > 70 ? dayText(date, span > 11 ? { month: "short", year: "2-digit" } : { month: "short" }) :
              dayText(date, { month: "short", day: "numeric" })}</text>)}
          {shown && <path className="crosshair" d={`M${left} ${margin.top}V${base}`} />}
          {!data.bar && data.series.map((name, series) => {
            const line = ordered.filter(point => point.series === series);
            return <path key={name} className={`line series-${series}`} d={line.map((point, index) => {
              const near = index > 0 && (time(point.on) - time(line[index - 1].on)) / day <= GAP_DAYS;
              return `${near ? "L" : "M"}${x(point).toFixed(1)} ${y(point.value).toFixed(1)}`;
            }).join("")} />;
          })}
        </g>
        {ordered.map((point, index) => <g key={point.key} data-point={point.key} role="button"
          tabIndex={point === active ? 0 : -1} aria-label={pointLabel(data, point)} aria-pressed={point.key === chosen}
          className={[point.key === chosen && "chosen", shown && point.key === active.key && "active"].filter(Boolean).join(" ")}
          onFocus={() => { setCurrent(point.key); setShown(true); }} onKeyDown={event => move(event, index)}>
          {data.bar ? point.value > 0 ? <path className="bar" d={(() => {
            const round = Math.min(4, bar / 2, base - y(point.value));
            const from = x(point) - bar / 2;
            return `M${from} ${base}V${y(point.value) + round}q0 ${-round} ${round} ${-round}h${bar - round * 2}q${round} 0 ${round} ${round}V${base}Z`;
          })()} /> : <Mark shape={0} hollow x={x(point)} y={base} size={3} /> : <>
            {point.contributors.length > 1 && <circle className="several" cx={x(point)} cy={y(point.value)} r={9} />}
            <Mark shape={point.series} x={x(point)} y={y(point.value)} hollow={point.hollow} />
          </>}
        </g>)}
      </svg>
      {shown && <div className="tooltip" aria-hidden="true"
        style={left > width / 2 ? { right: width - left + 12 } : { left: left + 12 }}>
        <span>{active.span ? `${longDate(active.span.first)} to ${longDate(active.span.last)}` : longDate(active.on)}</span>
        {together.map(point => <div key={point.key}>
          {data.series.length > 1 && <svg width="16" height="10"><path className={`line series-${point.series}`} d="M0 5H16" /></svg>}
          <strong>{point.shown}</strong> {data.series.length > 1 && data.series[point.series]}
          {point.note && <span>{point.note}</span>}
          {point.contributors.length > 1 && <span>{point.contributors.length} records</span>}
        </div>)}
      </div>}
    </div>
  </figure>;
}
