import json

import pandas as pd
import pytest

import src.api.data_loader as data_loader
from src.api.export_static import export
from src.api.handler import handler
from tests.test_api_data_loader import (
    YEAR,
    _metrics_payload,
    _write_json,
    _write_parquet,
    build_lake,
)


@pytest.fixture
def out(tmp_path, monkeypatch):
    lake = tmp_path / "lake"
    build_lake(lake)
    # The export needs every model/role; the shared lake has no Marcel pitchers.
    _write_parquet(
        lake,
        f"gold/predictions/marcel/pitcher/year={YEAR}/marcel_projections.parquet",
        pd.DataFrame(
            {"player_id": [20], "player_name": ["Delta, D"], "year": YEAR, "proj_era": [3.7]}
        ),
    )
    for model in ("marcel", "xgboost"):
        _write_json(
            lake,
            f"models/{model}/pitcher/year=2023/metrics.json",
            _metrics_payload({"era": (0.8, 1.0, 0.1)}),
        )
    monkeypatch.setenv("WEBAPP_DATA_DIR", str(lake))
    monkeypatch.setattr(data_loader, "_store", None)
    return tmp_path / "out"


def _api(path, **qs):
    event = {
        "requestContext": {"http": {"method": "GET", "path": path}},
        "queryStringParameters": {k: str(v) for k, v in qs.items()},
    }
    return json.loads(handler(event, None)["body"])


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_export_matches_api_bodies(out):
    export(YEAR, out)
    assert _read(out / "projections/xgboost/pitcher.json") == _api(
        "/api/projections", model="xgboost", role="pitcher", year=YEAR, limit=1000
    )
    assert _read(out / "accuracy/all.json") == _api("/api/accuracy", end_year=YEAR - 1)
    player = _read(out / "players/10.json")
    assert set(player) == {"xgboost", "marcel"}
    assert player["xgboost"] == _api("/api/player", player_id=10, year=YEAR)


def test_export_meta_pins_season_and_hides_source(out):
    export(YEAR, out)
    meta = _read(out / "meta.json")
    assert meta["default_year"] == YEAR
    assert meta["actuals_through"] is None
    assert "source" not in meta


def test_export_meta_records_actuals_cutoff(out):
    export(YEAR, out, actuals_through="July 2025")
    assert _read(out / "meta.json")["actuals_through"] == "July 2025"


def test_export_search_covers_index_and_every_hit_has_a_player_file(out):
    export(YEAR, out)
    results = _read(out / "search.json")["results"]
    assert len(results) == len(data_loader.get_store().name_index(YEAR))
    alpha = _api("/api/search", q="alpha", year=YEAR)["results"]
    assert alpha and all(hit in results for hit in alpha)
    assert all((out / f"players/{r['player_id']}.json").is_file() for r in results)


def test_export_removes_stale_players(out):
    stale = out / "players/999.json"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")
    export(YEAR, out)
    assert not stale.exists()


def test_export_missing_season_fails(out):
    with pytest.raises(RuntimeError, match="no data"):
        export(1999, out)
