import pandas as pd

from src.features import build_features


def games():
    rows = []
    for i in range(1, 7):
        for pid, team, opp in (("P1", "AAA", "BBB"), ("P2", "BBB", "AAA")):
            rows.append(dict(season="E2025", game_code=i, game_date=f"2025-10-{i:02d}",
                             player_id=pid, team=team, opponent=opp,
                             minutes=20.0, pts=i, reb=i, ast=i))
    return pd.DataFrame(rows)


def test_current_and_future_games_do_not_leak():
    df = games()
    changed = df.copy()
    changed.loc[changed["game_code"] >= 5, ["pts", "reb", "ast", "minutes"]] = 99

    def features_at_game_5(data):
        out = build_features(data)
        cols = [c for c in out.columns if any(k in c for k in ("roll", "allowed", "avg_all", "per_min"))]
        return out[out["game_code"] == 5].sort_values("player_id")[cols].reset_index(drop=True)

    pd.testing.assert_frame_equal(features_at_game_5(df), features_at_game_5(changed))


def test_rolling_average_uses_previous_games():
    out = build_features(games())
    row = out[(out["player_id"] == "P1") & (out["game_code"] == 4)].iloc[0]
    assert row["pts_roll_10"] == 2
    assert row["opp_pts_allowed_10"] == 2
