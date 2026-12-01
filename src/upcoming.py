"""Project each rotation player's NEXT game, using the real opponent and venue.

    python -m src.upcoming            # next 7 days, writes outputs/upcoming.csv
    python -m src.upcoming --days 14
"""
import argparse
import json
import urllib.request

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from .export import FEATURES
from .features import TARGETS, build_features, load_games, rotation_rows
from .ingest import ROOT
from .model import QUANTILES

SCHEDULE_URL = "https://feeds.incrowdsports.com/provider/euroleague-feeds/v2/competitions/E/seasons/{season}/games"
ACTIVE_DAYS = 30  # a player must have played in the 30 days before the latest data


def fetch_schedule(season: str) -> list:
    # The feed returns 50 games per page unless told otherwise; limit=500 returns the whole season.
    req = urllib.request.Request(SCHEDULE_URL.format(season=season) + "?limit=500",
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    total = payload.get("metadata", {}).get("totalItems")
    if total is not None and len(payload["data"]) != total:
        raise RuntimeError(f"Schedule incomplete: got {len(payload['data'])} of {total} games")
    return payload["data"]


def upcoming_games(schedule: list, played_codes: set, now: pd.Timestamp, days: int) -> pd.DataFrame:
    rows = []
    for g in schedule:
        when = pd.Timestamp(g["date"]).tz_convert("UTC").tz_localize(None)
        if g["code"] in played_codes or when <= now or when > now + pd.Timedelta(days=days):
            continue
        rows.append(dict(game_code=g["code"], kickoff_utc=when, round=g["round"]["round"],
                         home=g["home"]["code"], away=g["away"]["code"], venue=g["venue"]["name"]))
    return pd.DataFrame(rows, columns=["game_code", "kickoff_utc", "round", "home", "away", "venue"])


def project(df: pd.DataFrame, games: pd.DataFrame, season: str, quantiles=QUANTILES) -> pd.DataFrame:
    if games.empty:
        return pd.DataFrame()
    known = set(df["team"])
    unknown = (set(games["home"]) | set(games["away"])) - known
    if unknown:
        raise ValueError(f"Schedule team codes not found in your database: {sorted(unknown)}")

    latest = df["game_date"].max()
    last_row = df.sort_values(["game_date", "game_code"]).groupby("player_id").tail(1)
    active = last_row[last_row["game_date"] >= latest - pd.Timedelta(days=ACTIVE_DAYS)]

    # Each team's next game only
    sides = pd.concat([
        games.assign(team=games["home"], opponent=games["away"], is_home=1),
        games.assign(team=games["away"], opponent=games["home"], is_home=0),
    ]).sort_values(["kickoff_utc", "game_code"]).groupby("team").head(1)

    # One placeholder row per player, to be featurised exactly like a real game
    future = active[["player_id", "player", "team"]].merge(
        sides[["team", "game_code", "kickoff_utc", "opponent", "is_home", "round", "venue"]], on="team")
    future = future.assign(season=season, game_date=future["kickoff_utc"].dt.normalize(), _future=True)

    played = df.assign(_future=False)
    feats = build_features(pd.concat([played, future], ignore_index=True))
    fut = rotation_rows(feats[feats["_future"].astype(bool)])
    train = rotation_rows(feats[~feats["_future"].astype(bool)])
    if fut.empty:
        return pd.DataFrame()

    frames = []
    for target in TARGETS:
        preds = []
        for q in quantiles:
            model = HistGradientBoostingRegressor(
                loss="quantile", quantile=q, max_iter=200, learning_rate=0.03,
                max_leaf_nodes=15, min_samples_leaf=50, early_stopping=False, random_state=42)
            model.fit(train[FEATURES], train[target])
            preds.append(model.predict(fut[FEATURES]))
        ordered = np.sort(np.column_stack(preds), axis=1)  # fixes quantile crossing
        out = fut[["game_date", "game_code", "round", "venue", "player_id", "player", "team", "opponent", "is_home"]].copy()
        out["round"] = out["round"].astype(int)
        out["stat"] = target
        for i, q in enumerate(quantiles):
            out[f"p{int(round(q * 100))}"] = ordered[:, i].round(1)
        out["last10_avg"] = fut[f"{target}_roll_10"].round(1)
        out["season_avg"] = fut[f"{target}_avg_all"].round(1)
        frames.append(out)
    return pd.concat(frames, ignore_index=True).sort_values(["game_date", "game_code", "team", "player", "stat"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="E2026")
    ap.add_argument("--days", type=int, default=7)
    args = ap.parse_args()

    df = load_games()
    df["game_date"] = pd.to_datetime(df["game_date"])
    schedule = fetch_schedule(args.season)
    played = set(df.loc[df["season"] == args.season, "game_code"])
    games = upcoming_games(schedule, played, pd.Timestamp.now("UTC").tz_localize(None), args.days)
    print(f"Schedule has {len(schedule)} games; {len(games)} upcoming in the next {args.days} days")
    result = project(df, games, args.season)
    if result.empty:
        raise SystemExit("No projections: nothing upcoming, or no active players.")
    path = ROOT / "outputs" / "upcoming.csv"
    path.parent.mkdir(exist_ok=True)
    result.to_csv(path, index=False)
    print(f"Wrote {len(result)} rows ({result['player_id'].nunique()} players) to {path}")
    print(games.to_string(index=False))
