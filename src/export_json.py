"""Write next-game projections as predictions.json for the iOS app.

    python -m src.export_json              # next 7 days
    python -m src.export_json --days 14
"""
import argparse
import json
import zlib
from datetime import datetime, timezone

import pandas as pd

from .features import TARGETS, load_games
from .ingest import ROOT
from .upcoming import fetch_schedule, project, upcoming_games

OUT = ROOT / "ios" / "EuroLeagueStatPredictor" / "Resources" / "predictions.json"
QUANTILES5 = (0.1, 0.25, 0.5, 0.75, 0.9)
RECENT_GAMES = 10
ASSUMPTIONS = (
    "Projections are for each team's next scheduled game, using its real opponent. "
    "Injuries, rest decisions and lineup news are not known to the model. Games played "
    "away from a team's usual arena are still labelled home or away as the schedule lists them."
)


def app_player_id(player_id: str) -> int:
    """The app needs a whole-number id. 'P007200' keeps its number (7200). An id that
    contains letters gets a stable number from a checksum, kept far above the real ones."""
    clean = player_id.strip()
    digits = clean.lstrip("P")
    if digits.isdigit():
        return int(digits)
    return 10_000_000_000 + zlib.crc32(clean.encode())


def display_name(raw: str) -> str:
    """'BLAKENEY, ANTONIO' -> 'Antonio Blakeney'."""
    last, _, first = raw.partition(",")
    return f"{first.strip()} {last.strip()}".title().strip()


def to_payload(df: pd.DataFrame, result: pd.DataFrame, generated_at: datetime) -> dict:
    players = []
    for pid, rows in result.groupby("player_id"):
        first = rows.iloc[0]
        projection = {
            stat.upper(): {f"p{k}": float(max(r[f"p{k}"], 0.0)) for k in (10, 25, 50, 75, 90)}
            for stat, r in ((s, g.iloc[0]) for s, g in rows.groupby("stat"))
        }
        history = (df[df["player_id"] == pid]
                   .sort_values(["game_date", "game_code"], ascending=False).head(RECENT_GAMES))
        recent = [{
            "date": g["game_date"].strftime("%Y-%m-%d"),
            "opp": g["opponent"],
            "home": bool(g["is_home"]),
            "wl": None,
            "min": round(float(g["minutes"]), 1),
            "stats": {t.upper(): float(g[t]) for t in TARGETS},
        } for _, g in history.iterrows()]
        players.append({
            "id": app_player_id(pid),
            "name": display_name(first["player"]),
            "team": first["team"],
            "next_game": {
                "date": pd.Timestamp(first["game_date"]).strftime("%Y-%m-%d"),
                "opp": first["opponent"],
                "home": bool(first["is_home"]),
                "venue": first["venue"],
                "round": int(first["round"]),
            },
            "projection": projection,
            "recent": recent,
        })
    if len({p["id"] for p in players}) != len(players):
        raise ValueError("Two players ended up with the same app id")
    players.sort(key=lambda p: p["name"])
    last = df["game_date"].max().strftime("%Y-%m-%d")
    return {
        "generated_at": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "as_of": pd.Timestamp(result["game_date"].min()).strftime("%Y-%m-%d"),
        "trained_through": last,
        "data_through": last,
        "assumptions": ASSUMPTIONS,
        "stats": [t.upper() for t in TARGETS],
        "players": players,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="E2026")
    ap.add_argument("--days", type=int, default=7)
    args = ap.parse_args()

    df = load_games()
    df["game_date"] = pd.to_datetime(df["game_date"])
    played = set(df.loc[df["season"] == args.season, "game_code"])
    games = upcoming_games(fetch_schedule(args.season), played,
                           pd.Timestamp.now("UTC").tz_localize(None), args.days)
    result = project(df, games, args.season, quantiles=QUANTILES5)
    if result.empty:
        raise SystemExit("No projections: nothing upcoming, or no active players.")
    payload = to_payload(df, result, datetime.now(timezone.utc))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, separators=(",", ":")))
    print(f"Wrote {len(payload['players'])} players to {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
