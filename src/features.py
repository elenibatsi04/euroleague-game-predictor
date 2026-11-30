"""Pre-game features: every value uses only games played before that date."""
import sqlite3

import pandas as pd

from .ingest import DB_PATH

TARGETS = ["pts", "reb", "ast"]
MIN_PRIOR_GAMES = 3
MIN_ROLL_MINUTES = 12.0


def load_games(path=DB_PATH) -> pd.DataFrame:
    con = sqlite3.connect(path)
    df = pd.read_sql(
        "SELECT p.*, g.game_date FROM player_games p JOIN games g USING (season, game_code)", con
    )
    con.close()
    return df


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["game_date"] = pd.to_datetime(df["game_date"])
    df = df.sort_values(["player_id", "game_date", "game_code"]).reset_index(drop=True)

    by_player = df.groupby("player_id")
    df["prior_games"] = by_player.cumcount()
    df["days_rest"] = by_player["game_date"].diff().dt.days.fillna(7).clip(upper=7)
    for col in TARGETS + ["minutes"]:
        for window in (5, 10):
            df[f"{col}_roll_{window}"] = by_player[col].transform(
                lambda s: s.shift(1).rolling(window, min_periods=1).mean()
            )

    # Longer history and per-minute production
    for col in TARGETS + ["minutes"]:
        df[f"{col}_avg_all"] = by_player[col].transform(lambda s: s.shift(1).expanding().mean())
    for col in TARGETS:
        df[f"{col}_per_min_10"] = df[f"{col}_roll_10"] / df["minutes_roll_10"].where(df["minutes_roll_10"] > 0)

    # What each team allowed in its previous 10 games
    allowed = (
        df.groupby(["opponent", "season", "game_code", "game_date"], as_index=False)[TARGETS]
        .sum()
        .sort_values(["opponent", "game_date", "game_code"])
    )
    for col in TARGETS:
        allowed[f"opp_{col}_allowed_10"] = allowed.groupby("opponent")[col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean()
        )
    keys = ["opponent", "season", "game_code"]
    opp_cols = [f"opp_{c}_allowed_10" for c in TARGETS]
    return df.merge(allowed[keys + opp_cols], on=keys, how="left")


def rotation_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Players with enough history and a regular role, judged on past games only."""
    keep = (df["prior_games"] >= MIN_PRIOR_GAMES) & (df["minutes_roll_10"] >= MIN_ROLL_MINUTES)
    return df[keep]
