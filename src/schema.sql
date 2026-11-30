CREATE TABLE IF NOT EXISTS games (
    season     TEXT    NOT NULL,           -- e.g. E2026
    game_code  INTEGER NOT NULL,
    game_date  TEXT    NOT NULL,           -- ISO yyyy-mm-dd
    round      TEXT,
    home_team  TEXT    NOT NULL,
    away_team  TEXT    NOT NULL,
    PRIMARY KEY (season, game_code)
);

CREATE TABLE IF NOT EXISTS player_games (
    season     TEXT    NOT NULL,
    game_code  INTEGER NOT NULL,
    player_id  TEXT    NOT NULL,
    player     TEXT    NOT NULL,
    team       TEXT    NOT NULL,
    opponent   TEXT    NOT NULL,
    is_home    INTEGER NOT NULL CHECK (is_home IN (0, 1)),
    is_starter INTEGER NOT NULL,
    minutes    REAL    NOT NULL,
    pts INTEGER, reb INTEGER, ast INTEGER, stl INTEGER, tov INTEGER, blk INTEGER,
    fg2m INTEGER, fg2a INTEGER, fg3m INTEGER, fg3a INTEGER, ftm INTEGER, fta INTEGER,
    oreb INTEGER, dreb INTEGER, pir INTEGER,
    PRIMARY KEY (season, game_code, player_id),
    FOREIGN KEY (season, game_code) REFERENCES games (season, game_code)
);

CREATE INDEX IF NOT EXISTS idx_player_games_player ON player_games (player_id);
