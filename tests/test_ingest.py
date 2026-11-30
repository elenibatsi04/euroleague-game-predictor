"""Uses made-up data in the shape the parser expects. Does not prove the live API matches."""
from src import ingest

HEADER = {"CodeTeamA": "AAA ", "CodeTeamB": "BBB", "Date": "03/10/2025", "Round": "1"}


def player(pid, team, minutes="20:30", pts=10):
    row = {field: 1 for field in ingest.STAT_FIELDS.values()}
    row.update(Player_ID=f"{pid}   ", Player="TEST, PLAYER", Team=team,
               IsStarter=1, Minutes=minutes, Points=pts)
    return row


BOX = {"Live": False, "Stats": [
    {"PlayersStats": [player("P1", "AAA"), player("P2", "AAA", "DNP")]},
    {"PlayersStats": [player("P3", "BBB", pts=7)]},
]}


def test_parse_minutes():
    assert ingest.parse_minutes("27:30") == 27.5
    assert ingest.parse_minutes("DNP") == 0


def test_parse_skips_dnp_and_sets_opponent():
    game, rows = ingest.parse_game("E2025", 1, HEADER, BOX)
    assert game[2] == "2025-10-03"
    assert [r["player_id"] for r in rows] == ["P1", "P3"]
    assert (rows[1]["opponent"], rows[1]["is_home"]) == ("AAA", 0)


def test_save_twice_does_not_duplicate(tmp_path):
    con = ingest.connect(tmp_path / "t.db")
    for _ in range(2):
        ingest.save_game(con, *ingest.parse_game("E2025", 1, HEADER, BOX))
    assert con.execute("SELECT COUNT(*) FROM player_games").fetchone()[0] == 2
    assert ingest.last_games(con, "P3")[0][6] == 7


def test_load_season_stops_and_resumes(tmp_path, monkeypatch):
    def fake_fetch(endpoint, season, code):
        if code > 2:
            return None
        return HEADER if endpoint == "Header" else BOX

    monkeypatch.setattr(ingest, "fetch", fake_fetch)
    monkeypatch.setattr(ingest, "RAW_DIR", tmp_path / "raw")
    con = ingest.connect(tmp_path / "t.db")
    assert ingest.load_season(con, "E2025", max_gap=3, pause=0) == 2
    assert ingest.load_season(con, "E2025", max_gap=3, pause=0) == 0
