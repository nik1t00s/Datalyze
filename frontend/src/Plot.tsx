import { useState } from "react";
import type { Chart } from "./types";
const palette = ["#298a91", "#9980c7", "#d39c52"];
export default function Plot({ data }: { data: Chart }) {
  const [hover, setHover] = useState<number | null>(null);
  const width = 900,
    height = 360,
    pad = { left: 60, right: 25, top: 25, bottom: 68 },
    w = width - pad.left - pad.right,
    h = height - pad.top - pad.bottom;
  const values = data.rows.flatMap(
      (row) =>
        row.slice(1).filter((value) => typeof value === "number") as number[],
    ),
    min = Math.min(0, ...values),
    max = Math.max(1, ...values),
    range = max - min || 1;
  const y = (v: number) => pad.top + ((max - v) / range) * h;
  const x = (i: number) => pad.left + ((i + 0.5) / data.rows.length) * w;
  const step = Math.max(1, Math.ceil(data.rows.length / 8));
  return (
    <div className="plot-wrap">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${data.kind === "bar" ? "Столбчатый" : "Линейный"} график ${data.ys.join(", ")} по ${data.x}`}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <line
              x1={pad.left}
              x2={width - pad.right}
              y1={pad.top + t * h}
              y2={pad.top + t * h}
              className="grid-line"
            />
            <text
              x={pad.left - 12}
              y={pad.top + t * h + 4}
              textAnchor="end"
              className="axis-label"
            >
              {(max - t * range).toLocaleString("ru-RU", {
                maximumFractionDigits: 1,
              })}
            </text>
          </g>
        ))}
        {data.ys.map((name, s) =>
          data.kind === "line" ? (
            <path
              key={name}
              d={data.rows
                .map((row, i) =>
                  row[s + 1] === null
                    ? ""
                    : `${i === 0 || data.rows[i - 1][s + 1] === null ? "M" : "L"} ${x(i)} ${y(Number(row[s + 1]))}`,
                )
                .join(" ")}
              fill="none"
              stroke={palette[s]}
              strokeWidth="3"
              strokeLinejoin="round"
            />
          ) : (
            data.rows.map(
              (row, i) =>
                row[s + 1] !== null && (
                  <rect
                    key={name + i}
                    x={
                      x(i) -
                      (w / data.rows.length) * 0.37 +
                      (((s * w) / data.rows.length) * 0.74) / data.ys.length
                    }
                    y={y(Math.max(0, Number(row[s + 1])))}
                    width={((w / data.rows.length) * 0.74) / data.ys.length}
                    height={Math.max(
                      0.5,
                      Math.abs(y(Number(row[s + 1])) - y(0)),
                    )}
                    rx={Math.min(3, w / data.rows.length / 8)}
                    fill={palette[s]}
                    opacity={hover === null || hover === i ? 0.95 : 0.35}
                  />
                ),
            )
          ),
        )}
        {data.rows.map((row, i) => (
          <g key={i}>
            {i % step === 0 && (
              <text
                x={x(i)}
                y={height - 40}
                textAnchor="middle"
                className="axis-label"
              >
                {String(row[0]).slice(0, 14)}
              </text>
            )}
            <rect
              x={pad.left + (i / data.rows.length) * w}
              y={pad.top}
              width={w / data.rows.length}
              height={h}
              fill="transparent"
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
            >
              <title>
                {String(row[0]) +
                  "\n" +
                  data.ys
                    .map((name, s) => name + ": " + String(row[s + 1]))
                    .join("\n")}
              </title>
            </rect>
          </g>
        ))}
      </svg>
      <div className="plot-legend">
        {data.ys.map((name, i) => (
          <span key={name}>
            <i style={{ background: palette[i] }} />
            {name}
          </span>
        ))}
      </div>
      {hover !== null && data.rows[hover] && (
        <div className="plot-tooltip">
          <strong>{String(data.rows[hover][0])}</strong>
          {data.ys.map((name, i) => (
            <span key={name}>
              {name}: {String(data.rows[hover][i + 1] ?? "нет значения")}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
