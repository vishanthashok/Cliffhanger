"use client";

import { useEffect, useState, useTransition } from "react";
import RetentionChart from "@/components/RetentionChart";
import CliffReport from "@/components/CliffReport";
import CatalogInsights from "@/components/CatalogInsights";
import {
  analyzeEpisode,
  fetchEpisodes,
  type EpisodeInfo,
  type RetentionReport,
} from "@/lib/api";

export default function HomePage() {
  const [episodes, setEpisodes] = useState<EpisodeInfo[]>([]);
  const [selected, setSelected] = useState("night_shift_e1");
  const [report, setReport] = useState<RetentionReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeCliff, setActiveCliff] = useState<number | null>(null);
  const [isPending, startTransition] = useTransition();
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchEpisodes()
      .then((eps) => {
        setEpisodes(eps);
        if (eps[0]) setSelected(eps[0].episode_id);
      })
      .catch(() => {
        setEpisodes([
          { show_id: "night_shift", episode_id: "night_shift_e1" },
          { show_id: "night_shift", episode_id: "night_shift_e2" },
          { show_id: "night_shift", episode_id: "night_shift_e3" },
        ]);
      });
  }, []);

  const showId =
    episodes.find((e) => e.episode_id === selected)?.show_id || "night_shift";

  function handleAnalyze() {
    setError(null);
    setLoading(true);
    setActiveCliff(null);
    analyzeEpisode(showId, selected)
      .then((r) => {
        startTransition(() => setReport(r));
      })
      .catch((e: Error) => setError(e.message || "Analyze failed"))
      .finally(() => setLoading(false));
  }

  function scrollToCliff(second: number) {
    setActiveCliff(second);
    const el = document.getElementById(`cliff-${second}`);
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-5 pb-24 pt-10 md:px-8">
      <header className="mb-14 animate-rise">
        <p className="mb-3 font-mono text-xs uppercase tracking-[0.28em] text-signal/80">
          Showrunner control room
        </p>
        <h1 className="font-display text-5xl font-extrabold tracking-tight text-white md:text-7xl">
          Cliffhanger
        </h1>
        <p className="mt-4 max-w-xl text-base text-[#9aa3ab] md:text-lg">
          Find where viewers quit — and what was on screen when they did.
        </p>
      </header>

      <section className="mb-10 flex flex-col gap-4 sm:flex-row sm:items-end animate-rise"
        style={{ animationDelay: "80ms" }}
      >
        <label className="flex flex-1 flex-col gap-2">
          <span className="font-mono text-xs uppercase tracking-wider text-[#6b757e]">
            Episode
          </span>
          <select
            value={selected}
            onChange={(e) => {
              setSelected(e.target.value);
              setReport(null);
            }}
            className="border border-[#1c2228] bg-ink-900 px-4 py-3 font-mono text-sm text-white outline-none focus:border-signal"
          >
            {(episodes.length
              ? episodes
              : [{ show_id: "night_shift", episode_id: selected }]
            ).map((ep) => (
              <option key={ep.episode_id} value={ep.episode_id}>
                {ep.episode_id}
              </option>
            ))}
          </select>
        </label>
        <button
          onClick={handleAnalyze}
          disabled={loading || isPending}
          className="bg-signal px-8 py-3 font-display text-sm font-bold uppercase tracking-wider text-ink-950 transition hover:brightness-110 disabled:opacity-50"
        >
          {loading || isPending ? "Analyzing…" : "Analyze"}
        </button>
      </section>

      {(loading || isPending) && (
        <div className="mb-10 flex items-center gap-3 font-mono text-sm text-signal">
          <span className="inline-block h-2 w-2 rounded-full bg-signal animate-pulse-soft" />
          Querying ClickHouse · Gemini synthesizing report
        </div>
      )}

      {error && (
        <div className="mb-8 border border-cliff/40 bg-cliff-soft px-4 py-3 font-mono text-sm text-[#ffb0b6]">
          {error}
        </div>
      )}

      {report && (
        <div className="flex flex-col gap-16">
          <section className="animate-rise">
            <div className="mb-4 flex items-baseline justify-between gap-4">
              <h2 className="font-display text-2xl font-bold text-white">
                Retention curve
              </h2>
              <span className="font-mono text-xs text-[#6b757e]">
                {report.episode_id} · red = cliff
              </span>
            </div>
            <div className="border border-[#1c2228] bg-ink-900/60 p-3 md:p-5">
              <RetentionChart
                curve={report.retention_curve}
                cliffs={report.cliffs}
                onCliffClick={(c) => scrollToCliff(c.video_second)}
              />
            </div>
          </section>

          <section className="animate-rise" style={{ animationDelay: "120ms" }}>
            <h2 className="mb-6 font-display text-2xl font-bold text-white">
              Ranked drop-offs
            </h2>
            <CliffReport
              cliffs={report.cliffs}
              activeSecond={activeCliff}
              onSelect={(c) => setActiveCliff(c.video_second)}
            />
          </section>

          <section className="animate-rise" style={{ animationDelay: "200ms" }}>
            <h2 className="mb-6 font-display text-2xl font-bold text-white">
              Catalog patterns
            </h2>
            <CatalogInsights insights={report.catalog_insights} />
          </section>
        </div>
      )}

      {!report && !loading && !error && (
        <p className="mt-16 max-w-md font-mono text-sm text-[#5a6570]">
          Select an episode and hit Analyze. Cliffhanger reconstructs the
          retention curve in ClickHouse, detects cliffs with window functions,
          and asks Gemini why viewers left.
        </p>
      )}
    </main>
  );
}
