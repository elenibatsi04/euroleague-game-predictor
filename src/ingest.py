"""Load EuroLeague box scores into SQLite.

    python -m src.ingest --probe E2025 1           # print the raw API reply for one game
    python -m src.ingest E2024 E2025 E2026         # load seasons (safe to re-run)

The JSON field names used here have NOT been checked against the live API.
Run --probe first; a missing field raises KeyError instead of storing blanks.
"""
import argparse
import json
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "euroleague.db"
RAW_DIR = ROOT / "data" / "raw"
BASE = "https://live.euroleague.net/api"

STAT_FIELDS = {
    "pts": "Points", "reb": "TotalRebounds", "ast": "Assistances", "stl": "Steals",
    "tov": "Turnovers", "blk": "BlocksFavour",
    "fg2m": "FieldGoalsMade2", "fg2a": "FieldGoalsAttempted2",
    "fg3m": "FieldGoalsMade3", "fg3a": "FieldGoalsAttempted3",
    "ftm": "FreeThrowsMade", "fta": "FreeThrowsAttempted",
    "oreb": "OffensiveRebounds", "dreb": "DefensiveRebounds", "pir": "Valuation",
}


def fetch(endpoint: str, season: str, game_code: int, retries: int = 3):
    """Return parsed JSON, or None if there is no such game. Network errors raise."""
    query = urllib.parse.urlencode({"gamecode": game_code, "seasoncode": season})
    req = urllib.request.Request(f"{BASE}/{endpoint}?{query}", headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode("utf-8-sig").strip()
            return json.loads(body) if body else None
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            if attempt == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
        time.sleep(2 * (attempt + 1))


def parse_minutes(value) -> float:
    """'27:30' -> 27.5; 'DNP' or blank -> 0."""
    text = str(value or "").strip()
    if ":" not in text:
        return 0.0
    mins, secs = text.split(":")[:2]
    return int(mins) + int(secs) / 60


def parse_game(season: str, game_code: int, header: dict, box: dict):
    home, away = header["CodeTeamA"].strip(), header["CodeTeamB"].strip()
    date = datetime.strptime(header["Date"].strip(), "%d/%m/%Y").date().isoformat()
    game = (season, game_code, date, str(header.get("Round", "")).strip(), home, away)

    rows = []
    for side in box["Stats"]:
        for p in side["PlayersStats"]:
            minutes = parse_minutes(p["Minutes"])
            if minutes == 0:
                continue
            team = p["Team"].strip()
            if team not in (home, away):
                raise ValueError(f"{season} #{game_code}: team {team!r} is not {home} or {away}")
            row = {
                "season": season, "game_code": game_code,
                "player_id": p["Player_ID"].strip(), "player": p["Player"].strip(),
                "team": team, "opponent": away if team == home else home,
                "is_home": int(team == home), "is_starter": int(p["IsStarter"]),
                "minutes": round(minutes, 2),
            }
            row.update({col: int(p[field]) for col, field in STAT_FIELDS.items()})
            rows.append(row)
    return game, rows


def connect(path=DB_PATH) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((ROOT / "src" / "schema.sql").read_text())
    return con


def save_game(con: sqlite3.Connection, game, rows) -> None:
    if not rows:
        raise ValueError(f"No players with minutes for game {game[:2]}")
    cols = list(rows[0])
    sql = (f"INSERT OR REPLACE INTO player_games ({','.join(cols)}) "
           f"VALUES ({','.join(':' + c for c in cols)})")
    with con:  # one transaction per game
        con.execute("DELETE FROM player_games WHERE season = ? AND game_code = ?", game[:2])
        con.execute("INSERT OR REPLACE INTO games VALUES (?,?,?,?,?,?)", game)
        con.executemany(sql, rows)


def load_season(con, season: str, max_gap: int = 20, pause: float = 0.5) -> int:
    """Walk game codes upward; stop after `max_gap` unplayed codes in a row."""
    stored = {r[0] for r in con.execute("SELECT game_code FROM games WHERE season = ?", (season,))}
    code, gap, added = 0, 0, 0
    while gap < max_gap:
        code += 1
        if code in stored:
            gap = 0
            continue
        header = fetch("Header", season, code)
        box = fetch("Boxscore", season, code) if header else None
        time.sleep(pause)
        if not box or box.get("Live"):
            gap += 1
            continue
        gap = 0
        game, rows = parse_game(season, code, header, box)
        save_game(con, game, rows)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        (RAW_DIR / f"{season}_{code}.json").write_text(json.dumps({"header": header, "box": box}))
        added += 1
    return added


def last_games(con, player_id: str, n: int = 10):
    return con.execute(
        """SELECT g.game_date, p.player, p.team, p.opponent, p.is_home,
                  p.minutes, p.pts, p.reb, p.ast
           FROM player_games p JOIN games g USING (season, game_code)
           WHERE p.player_id = ? ORDER BY g.game_date DESC LIMIT ?""",
        (player_id, n),
    ).fetchall()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("seasons", nargs="*", default=["E2024", "E2025", "E2026"])
    ap.add_argument("--probe", nargs=2, metavar=("SEASON", "GAME_CODE"))
    args = ap.parse_args()

    if args.probe:
        season, code = args.probe[0], int(args.probe[1])
        for endpoint in ("Header", "Boxscore"):
            print(f"--- {endpoint}")
            print(json.dumps(fetch(endpoint, season, code), indent=2)[:3000])
    else:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        con = connect()
        for season in args.seasons:
            print(f"{season}: added {load_season(con, season)} games")
        con.close()
