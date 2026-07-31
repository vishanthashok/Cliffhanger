"use client";

export default function CatalogInsights({ insights }: { insights: string[] }) {
  if (!insights?.length) return null;

  return (
    <ul className="flex flex-col gap-3">
      {insights.map((line, i) => (
        <li
          key={i}
          className="border-l border-signal/40 pl-4 text-sm leading-relaxed text-[#c5cbd0]"
        >
          {line}
        </li>
      ))}
    </ul>
  );
}
