"""Export the HTTP API's responses as static JSON for the frontend.

The site is served entirely from these files, so it needs no running backend.
Every body except the search index comes from the API's own route handler, so
the files cannot drift from what ``/api/*`` would have answered.

Point ``WEBAPP_DATA_DIR`` at a local copy of the data lake (see ``data_loader``),
then run from the repo root::

    python -m src.api.export_static --year 2026 --actuals-through "July 2026"

If it is unset, the lake is read from the ``S3_BUCKET`` bucket instead.

Layout under ``--out`` (default ``frontend/public/data``)::

    meta.json
    search.json
    projections/{model}/{role}.json
    accuracy/{all|batter|pitcher}.json
    players/{player_id}.json            # {model: body, or null when no data}
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .data_loader import (
    ARCHETYPE_ROLES,
    PROJECTION_MODELS,
    VALID_ROLES,
    LakeStore,
    get_store,
    search_rows,
)
from .handler import handler

DEFAULT_OUT = Path("frontend/public/data")
_MAX_ROWS = 1000  # the API's own limit cap


def _get(path: str, **params: Any) -> Optional[Dict[str, Any]]:
    """Body of one API route; None on 404, raises on any other failure."""
    resp = handler(
        {
            "requestContext": {"http": {"method": "GET", "path": path}},
            "queryStringParameters": {k: str(v) for k, v in params.items()},
        },
        None,
    )
    body = json.loads(resp["body"])
    if resp["statusCode"] == 404:
        return None
    if resp["statusCode"] != 200:
        raise RuntimeError(f"{path} {params} -> {resp['statusCode']}: {body.get('error')}")
    return body


def _require(path: str, **params: Any) -> Dict[str, Any]:
    body = _get(path, **params)
    if body is None:
        raise RuntimeError(f"no data for {path} {params}")
    return body


def _write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # allow_nan=False: browsers reject the bare NaN Python would otherwise emit.
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path.write_text(text, encoding="utf-8")


def player_ids(store: LakeStore, year: int) -> List[int]:
    """Every player any page can link to: projected, clustered, or a neighbor."""
    ids: Set[int] = set()
    for role in VALID_ROLES:
        frames = [store.projections(model, role, year) for model in PROJECTION_MODELS]
        frames.append(store.training_frame(role, year))
        for df in frames:
            if df is not None:
                ids.update(int(i) for i in df["player_id"])
    for role in ARCHETYPE_ROLES:
        adf = store.archetypes(role, year)
        if adf is not None:
            ids.update(int(i) for i in adf["player_id"])
        ndf = store.neighbors(role, year)
        if ndf is not None:
            ids.update(int(i) for i in ndf["player_id"])
            ids.update(int(i) for i in ndf["neighbor_player_id"])
    return sorted(ids)


def export(year: int, out: Path, actuals_through: Optional[str] = None) -> Dict[str, int]:
    """Write the full static dataset for one season; returns file counts.

    ``actuals_through`` is display text for when the season's actuals stop, e.g.
    "July 2026"; None means the season is complete or still updating.
    """
    store = get_store()

    meta = _require("/api/meta")
    _write(
        out / "meta.json",
        {
            "ok": True,
            "default_year": year,
            "actuals_through": actuals_through,
            **{k: meta[k] for k in ("roles", "archetype_roles", "models")},
        },
    )

    for model in PROJECTION_MODELS:
        for role in VALID_ROLES:
            body = _require(
                "/api/projections", model=model, role=role, year=year, limit=_MAX_ROWS
            )
            if body["count"] != body["total"]:
                raise RuntimeError(f"{model}/{role} truncated: {body['count']}/{body['total']}")
            _write(out / "projections" / model / f"{role}.json", body)

    # The exported season may be partly played, so its errors aren't comparable
    # with full-season backtests: stop at the last completed season.
    for role in ("all", *VALID_ROLES):
        _write(
            out / "accuracy" / f"{role}.json",
            _require("/api/accuracy", role=role, end_year=year - 1),
        )

    index = store.name_index(year).sort_values("player_name", kind="stable")
    hits = search_rows(index, store.labels(year))
    _write(out / "search.json", {"ok": True, "results": hits})

    players_dir = out / "players"
    written: Set[str] = set()
    for pid in player_ids(store, year):
        bodies = {
            model: _get("/api/player", player_id=pid, year=year, model=model)
            for model in PROJECTION_MODELS
        }
        if any(bodies.values()):
            _write(players_dir / f"{pid}.json", bodies)
            written.add(f"{pid}.json")
    for stale in players_dir.glob("*.json"):
        if stale.name not in written:
            stale.unlink()

    return {"players": len(written), "search_rows": len(hits)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", type=int, required=True, help="season to export")
    parser.add_argument(
        "--actuals-through",
        help='when the season\'s actuals stop, as shown on the site (e.g. "July 2026")',
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    counts = export(args.year, args.out, args.actuals_through)
    print(f"Exported season {args.year} to {args.out}: {counts}")


if __name__ == "__main__":
    main()
