"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Cliff } from "@/lib/api";

type Point = { video_second: number; viewers: number };

function fmtTime(seconds: number) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export default function RetentionChart({
  curve,
  cliffs,
  onCliffClick,
}: {
  curve: Point[];
  cliffs: Cliff[];
  onCliffClick?: (cliff: Cliff) => void;
}) {
  const cliffSeconds = new Set(cliffs.map((c) => c.video_second));
  const cliffBySecond = Object.fromEntries(
    cliffs.map((c) => [c.video_second, c])
  );

  // Downsample for chart performance while keeping cliff points
  const step = Math.max(1, Math.floor(curve.length / 400));
  const data = curve.filter(
    (p, i) => i % step === 0 || cliffSeconds.has(p.video_second)
  );

  return (
    <div className="h-[340px] w-full md:h-[420px]">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 16, right: 24, left: 8, bottom: 8 }}>
          <CartesianGrid stroke="#1c2228" strokeDasharray="3 6" />
          <XAxis
            dataKey="video_second"
            tickFormatter={fmtTime}
            stroke="#5a6570"
            tick={{ fill: "#8b959e", fontFamily: "IBM Plex Mono", fontSize: 11 }}
            axisLine={{ stroke: "#1c2228" }}
          />
          <YAxis
            stroke="#5a6570"
            tick={{ fill: "#8b959e", fontFamily: "IBM Plex Mono", fontSize: 11 }}
            axisLine={{ stroke: "#1c2228" }}
            width={56}
          />
          <Tooltip
            contentStyle={{
              background: "#0c0e10",
              border: "1px solid #1c2228",
              borderRadius: 0,
              fontFamily: "IBM Plex Mono",
              fontSize: 12,
            }}
            labelFormatter={(v) => `t=${fmtTime(Number(v))}`}
            formatter={(value: number) => [value.toLocaleString(), "viewers"]}
          />
          <Line
            type="monotone"
            dataKey="viewers"
            stroke="#3dffa8"
            strokeWidth={2}
            dot={false}
            isAnimationActive
            animationDuration={900}
          />
          {cliffs.map((c) => {
            const pt = curve.find((p) => p.video_second === c.video_second);
            if (!pt) return null;
            return (
              <ReferenceDot
                key={c.video_second}
                x={c.video_second}
                y={pt.viewers}
                r={7}
                fill="#ff3b4a"
                stroke="#070809"
                strokeWidth={2}
                ifOverflow="extendDomain"
                style={{ cursor: "pointer" }}
                onClick={() => onCliffClick?.(cliffBySecond[c.video_second])}
              />
            );
          })}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
