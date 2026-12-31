import { useMeta } from "./useMeta";

/**
 * Season the site displays: the one the static data was exported for. `year` is
 * undefined while loading — gate queries on it.
 */
export function useSeasonYear(): { year?: number; isLoading: boolean } {
  const meta = useMeta();
  return { year: meta.data?.default_year, isLoading: meta.isLoading };
}
