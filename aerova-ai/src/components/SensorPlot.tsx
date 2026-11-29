import { useReducedMotion } from "framer-motion";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
export type PlotRow = { x: string; [key: string]: string | number | undefined };
export default function Plot({
  data,
  series,
  unit = "",
  type = "line",
  height = 225,
}: {
  data: PlotRow[];
  series: { key: string; label: string; color?: string; dash?: boolean }[];
  unit?: string;
  type?: "line" | "area" | "bar";
  height?: number;
}) {
  const reduced = useReducedMotion();
  const colors = ["#3d8759", "#b38143", "#36888b"];
  const Chart =
    type === "bar" ? BarChart : type === "area" ? AreaChart : LineChart;
  if (!data.length)
    return <div className="empty-state">No readings match these filters.</div>;
  return (
    <figure className="plot">
      <div
        style={{ height }}
        role="img"
        aria-label={
          series.map((s) => s.label).join(", ") +
          (unit ? " in " + unit : "") +
          " from " +
          data[0].x +
          " to " +
          data.at(-1)?.x
        }
      >
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <Chart
            data={data}
            margin={{ top: 12, right: 12, bottom: 3, left: 0 }}
          >
            <CartesianGrid
              stroke="var(--app-line)"
              vertical={false}
              strokeDasharray="3 4"
            />
            <XAxis
              dataKey="x"
              minTickGap={30}
              axisLine={false}
              tickLine={false}
              tick={{ fill: "var(--muted)", fontSize: 10 }}
            />
            <YAxis
              width={44}
              domain={type === "bar" ? [0, "auto"] : ["auto", "auto"]}
              axisLine={false}
              tickLine={false}
              tick={{ fill: "var(--muted)", fontSize: 10 }}
            />
            <Tooltip
              contentStyle={{
                background: "var(--paper)",
                color: "var(--ink)",
                border: "1px solid var(--app-line)",
                borderRadius: 6,
                fontSize: 12,
              }}
              formatter={(v) => [String(v) + (unit ? " " + unit : "")]}
            />
            {series.map((s, i) =>
              type === "bar" ? (
                <Bar
                  key={s.key}
                  dataKey={s.key}
                  name={s.label}
                  fill={s.color ?? colors[i % 3]}
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={!reduced}
                  animationDuration={400}
                />
              ) : type === "area" ? (
                <Area
                  key={s.key}
                  type="monotone"
                  dataKey={s.key}
                  name={s.label}
                  strokeWidth={2.5}
                  stroke={s.color ?? colors[i % 3]}
                  fill={s.color ?? colors[i % 3]}
                  fillOpacity={0.13}
                  isAnimationActive={!reduced}
                  animationDuration={400}
                />
              ) : (
                <Line
                  key={s.key}
                  type="monotone"
                  dataKey={s.key}
                  name={s.label}
                  strokeWidth={2.5}
                  stroke={s.color ?? colors[i % 3]}
                  strokeDasharray={s.dash ? "5 4" : undefined}
                  dot={false}
                  isAnimationActive={!reduced}
                  animationDuration={400}
                />
              ),
            )}
          </Chart>
        </ResponsiveContainer>
      </div>
      <figcaption>
        {series.map((s, i) => (
          <span key={s.key}>
            <i style={{ background: s.color ?? colors[i % 3] }} />
            {s.label}
            {unit ? " · " + unit : ""}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
