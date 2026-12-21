import json
from datetime import datetime, timezone

import pandas as pd

from src.export_json import QUANTILES5, app_player_id, display_name, to_payload
from src.features import build_features  # noqa: F401
from src.upcoming import project, upcoming_games
from tests.test_upcoming import NOW, history, schedule


def make_payload():
    df = history()
    games = upcoming_games(schedule(), {1}, NOW, days=7)
    result = project(df, games, "E2025", quantiles=QUANTILES5)
    return to_payload(df, result, datetime(2025, 11, 20, tzinfo=timezone.utc)), result


def test_payload_has_what_the_app_expects():
    payload, _ = make_payload()
    json.dumps(payload)  # must be serialisable
    assert payload["stats"] == ["PTS", "REB", "AST"]
    assert len(payload["players"]) == 10
    p = payload["players"][0]
    assert isinstance(p["id"], int)
    assert set(p["projection"]) == {"PTS", "REB", "AST"}
    q = p["projection"]["PTS"]
    assert list(q) == ["p10", "p25", "p50", "p75", "p90"]
    assert q["p10"] <= q["p25"] <= q["p50"] <= q["p75"] <= q["p90"]
    assert p["next_game"]["opp"] in ("A", "B") and isinstance(p["next_game"]["home"], bool)
    assert 0 < len(p["recent"]) <= 10
    assert set(p["recent"][0]["stats"]) == {"PTS", "REB", "AST"}


def test_recent_games_are_newest_first_and_before_the_next_game():
    payload, _ = make_payload()
    dates = [g["date"] for g in payload["players"][0]["recent"]]
    assert dates == sorted(dates, reverse=True)
    assert dates[0] < payload["players"][0]["next_game"]["date"]


def test_display_name():
    assert display_name("BLAKENEY, ANTONIO") == "Antonio Blakeney"


def test_player_ids_with_letters_still_get_a_number():
    assert app_player_id("P007200") == 7200
    assert app_player_id("P007200   ") == 7200
    odd = app_player_id("PJUJ")
    assert odd >= 10_000_000_000 and odd == app_player_id("PJUJ")
    assert odd != app_player_id("PABC")
