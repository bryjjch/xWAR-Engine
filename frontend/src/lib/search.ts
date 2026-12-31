/**
 * Client-side mirror of the API's name matching (`search_players` in
 * `src/api/data_loader.py`). Names are stored in either "Last, First" or
 * "First Last" order, so both sides are tokenised before comparing — that is
 * what lets "Ernie Clement", "Clement, Ernie" and "clement" all land on the
 * same player.
 */

const NON_WORD = /[^a-z0-9]+/;

/** Lowercased, accent-folded word tokens: "Acuña Jr., Ronald" → ["acuna", "jr", "ronald"]. */
export function nameTokens(text: string): string[] {
  return text
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .split(NON_WORD)
    .filter(Boolean);
}

/** True when every term is a substring of some token of `name`, in any order. */
export function matchesAllTerms(name: string, terms: string[]): boolean {
  const tokens = nameTokens(name);
  return terms.every((term) => tokens.some((token) => token.includes(term)));
}
