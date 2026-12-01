import numpy as np
import pandas as pd
import pytest

from src.upcoming import project, upcoming_games

NOW = pd.Timestamp("2025-11-20")


def schedule():
    def g(code, date, home, away):
        return {"code": code, "date": date, "round": {"round": 9}, "venue": {"name": "ARENA"},
                "home": {"code": home}, "away": {"code": away}}
    return [g(1, "2025-11-10T18:00:00.000Z", "A", "B"),   # already played
            g(30, "2025-11-22T18:00:00.000Z", "A", "B"),  # upcoming
            g(31, "2025-11-23T18:00:00.000Z", "B", "A"),  # later: not each team's next game
            g(32, "2026-04-01T18:00:00.000Z", "A", "B")]  # too far ahead


def history():
    rng = np.random.default_rng(0)
    return pd.DataFrame([
        dict(season="E2025", game_code=i, game_date=pd.Timestamp("2025-10-01") + pd.Timedelta(days=i),
             player_id=str(p), player=f"P{p}", team="AB"[p % 2], opponent="BA"[p % 2],
             is_home=p % 2, minutes=22.0, pts=rng.poisson(9), reb=rng.poisson(3), ast=rng.poisson(2))
        for i in range(1, 15) for p in range(10)])


def test_only_future_unplayed_games_in_window_are_kept():
    games = upcoming_games(schedule(), {1}, NOW, days=7)
    assert list(games["game_code"]) == [30, 31]


def test_each_player_gets_one_projection_per_stat_for_the_teams_next_game():
    games = upcoming_games(schedule(), {1}, NOW, days=7)
    out = project(history(), games, "E2025")
    assert set(out["game_code"]) == {30}
    assert not out.duplicated(["player_id", "stat"]).any()
    assert len(out) == 10 * 3
    assert (out["p10"] <= out["p90"]).all()
    home = out.groupby("team")["is_home"].first()
    assert home["A"] == 1 and home["B"] == 0


def test_unknown_team_code_is_reported():
    games = upcoming_games(schedule(), {1}, NOW, days=7).assign(home="ZZZ")
    with pytest.raises(ValueError):
        project(history(), games, "E2025")
