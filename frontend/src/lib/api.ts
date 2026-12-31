import type {
  AccuracyResponse,
  MetaResponse,
  Model,
  PlayerResponse,
  ProjectionsResponse,
  Role,
  SearchIndex,
} from "./types";

// Static JSON in public/data, written by `python -m src.api.export_static`.
const DATA_ROOT = "/data";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function load<T>(path: string): Promise<T> {
  const res = await fetch(`${DATA_ROOT}/${path}`, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new ApiError(res.status, `Request failed (${res.status})`);
  // A host with an SPA fallback answers a missing file with index.html and a 200.
  if (!res.headers.get("content-type")?.includes("json")) {
    throw new ApiError(404, `No data at ${path}`);
  }
  return (await res.json()) as T;
}

export const api = {
  meta: () => load<MetaResponse>("meta.json"),
  projections: (p: { role: Role; model: Model }) =>
    load<ProjectionsResponse>(`projections/${p.model}/${p.role}.json`),
  player: async (p: { player_id: number; model: Model }) => {
    const byModel = await load<Record<Model, PlayerResponse | null>>(
      `players/${p.player_id}.json`,
    );
    const body = byModel[p.model];
    if (!body) throw new ApiError(404, `No data for player ${p.player_id}`);
    return body;
  },
  accuracy: (p: { role: "all" | Role }) => load<AccuracyResponse>(`accuracy/${p.role}.json`),
  searchIndex: () => load<SearchIndex>("search.json"),
};
