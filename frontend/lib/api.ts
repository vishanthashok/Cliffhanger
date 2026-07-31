export type Cliff = {
  timestamp: string;
  video_second: number;
  pct_lost: number;
  viewers_lost: number;
  scene_type: string;
  cause: string;
  fix: string;
};

export type RetentionReport = {
  show_id: string;
  episode_id: string;
  retention_curve: { video_second: number; viewers: number }[];
  cliffs: Cliff[];
  catalog_insights: string[];
};

export type EpisodeInfo = {
  show_id: string;
  episode_id: string;
};

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function fetchEpisodes() {
  return request<EpisodeInfo[]>("/episodes");
}

export function analyzeEpisode(show_id: string, episode_id: string) {
  return request<RetentionReport>("/analyze", {
    method: "POST",
    body: JSON.stringify({ show_id, episode_id }),
  });
}

export function fetchRetention(show_id: string, episode_id: string) {
  return request<{ video_second: number; viewers: number }[]>(
    `/retention/${encodeURIComponent(show_id)}/${encodeURIComponent(episode_id)}`
  );
}
