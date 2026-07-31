"use client";

import type { Cliff } from "@/lib/api";

export default function CliffReport({
  cliffs,
  activeSecond,
  onSelect,
}: {
  cliffs: Cliff[];
  activeSecond?: number | null;
  onSelect?: (cliff: Cliff) => void;
}) {
  if (!cliffs.length) {
    return (
      <p className="text-sm text-[#8b959e]">No significant cliffs detected.</p>
    );
  }

  return (
    <ol className="flex flex-col gap-4">
      {cliffs.map((c, i) => {
        const active = activeSecond === c.video_second;
        return (
          <li
            key={`${c.video_second}-${i}`}
            id={`cliff-${c.video_second}`}
            onClick={() => onSelect?.(c)}
            className={`cursor-pointer border-l-2 py-3 pl-4 transition-colors duration-300 ${
              active
                ? "border-cliff bg-cliff-soft"
                : "border-[#1c2228] hover:border-cliff/60"
            }`}
          >
            <div className="mb-2 flex flex-wrap items-baseline gap-3">
              <span className="font-mono text-xl tracking-tight text-cliff">
                {c.timestamp}
              </span>
              <span className="font-mono text-sm text-[#ff8a93]">
                −{c.pct_lost}%
              </span>
              <span className="font-mono text-xs uppercase tracking-wider text-[#8b959e]">
                {c.viewers_lost.toLocaleString()} lost · {c.scene_type}
              </span>
            </div>
            <p className="mb-2 max-w-2xl text-sm leading-relaxed text-[#d4d8dc]">
              {c.cause}
            </p>
            <p className="max-w-2xl text-sm leading-relaxed text-signal">
              <span className="font-mono text-xs uppercase tracking-wider text-signal/70">
                Fix ·{" "}
              </span>
              {c.fix}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
