# EuroLeague Game Predictor

Forecasts EuroLeague players' **points, rebounds and assists** for upcoming games, with an 80% prediction range
(10th to 90th percentile). It collects box scores into SQLite, builds features from past games only, trains quantile
gradient-boosting models, and publishes the results in a Tableau Public dashboard and a SwiftUI iOS app.
Projections refresh automatically every day.

<img width="603" height="1311" alt="image" src="https://github.com/user-attachments/assets/322c77b9-0e2f-414d-a3ad-66d0284e8e5e" />

<img width="603" height="1311" alt="image" src="https://github.com/user-attachments/assets/e1f10559-46d8-4500-a571-33b00b1f19e6" />

<img width="603" height="1311" alt="image" src="https://github.com/user-attachments/assets/c4d4575c-6d0a-4dd0-8dde-98785d113603" />

<img width="603" height="1311" alt="image" src="https://github.com/user-attachments/assets/580c0e22-6cd3-4821-aa23-315f120a8bee" />


## Results

Models are scored against two simple baselines: the player's average over his last 10 games, and his average over all
earlier games. Numbers are mean absolute error (MAE), so lower is better. Only rotation players are scored (at least 3
earlier games and an average of 12+ minutes over the last 10), and games a player didn't play are excluded.

**2025-26** (trained on 2024-25, 7,188 player-games per stat)

| Stat | Last-10 avg | All-games avg | Model | 80% range actually covers |
|---|---|---|---|---|
| Points | 4.366 | 4.396 | **4.333** | 75.6% |
| Rebounds | 1.626 | 1.614 | **1.599** | 84.8% |
| Assists | 1.208 | 1.210 | **1.180** | 86.1% |

**2026-27, games through 25 November** (trained on 2024-26)

| Stat | Last-10 avg | Model | Model, retrained before each game day | 80% range covers (retrained) |
|---|---|---|---|---|
| Points | 4.347 | 4.237 | **4.227** | 76.7% |
| Rebounds | 1.671 | 1.653 | **1.636** | 87.0% |
| Assists | 1.210 | 1.139 | **1.137** | 89.5% |

The model beats both baselines, but the gains are modest: about 1% to 6% lower error, largest for assists. Resampling
whole games, the gain over the last-10 baseline was clearly above zero for assists in both seasons, for rebounds in 2025-26
and for points in 2026-27. For points in 2025-26 and rebounds in 2026-27, a gain of zero was still plausible.

## How it works

| File | What it does |
|---|---|
| `src/ingest.py`, `src/schema.sql` | Downloads box scores from the EuroLeague live API into SQLite. Safe to re-run; only new games are fetched. |
| `src/features.py` | Rolling 5 and 10 game averages, all-games averages, days of rest, home or away, and what the opponent allowed in its last 10 games. Every value uses only earlier games (`shift(1)`). |
| `src/baseline.py` | Error of the last-10-games average. |
| `src/model.py` | Quantile `HistGradientBoostingRegressor` models (10th, 50th and 90th percentile). Four feature sets are compared on the later part of 2024-25, then the chosen one is scored on 2025-26. |
| `src/export.py` | Predictions next to actual results, for the Tableau dashboard. Each season is predicted by a model trained only on earlier seasons. |
| `src/daily.py` | Walk-forward evaluation: retrains before every 2026-27 game day on everything played earlier. |
| `src/upcoming.py` | Projects each team's next scheduled game, using the real opponent and venue from the schedule feed. |
| `src/export_json.py` | Writes `predictions.json` for the iOS app. |

Time-based splits are used throughout, never a random mix. The test suite (16 tests) includes a check that changing a
game's result, or any later one, doesn't change the features used to predict it.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
python -m src.ingest --probe E2025 1     # compare with the official box score first
python -m src.ingest E2024 E2025 E2026   # download seasons
python -m src.model --test               # choose features on 2024-25, score on 2025-26
python -m src.export                     # outputs/predictions.csv, for Tableau
python -m src.daily                      # outputs/predictions_daily.csv
python -m src.upcoming                   # next games, outputs/upcoming.csv
python -m src.export_json                # predictions.json for the app
```

## Daily updates

`.github/workflows/daily.yml` runs every day at 06:00 UTC. It downloads new games, rebuilds the projections for the next
7 days and commits `predictions.json`. The iOS app can fetch that file from this repository.

## iOS app

SwiftUI, iOS 17+. The main screen lists the coming games grouped by round. Tap a game to see both teams' players with
projected points, rebounds and assists, and tap a player for the 80% range and his last 10 games. The model runs in
Python and the app only displays the exported file.

```bash
cd ios && brew install xcodegen && xcodegen generate && open EuroLeagueStatPredictor.xcodeproj
```

To get fresh projections without rebuilding, open the app's Settings and paste:
`https://raw.githubusercontent.com/elenibatsi04/euroleague-game-predictor/main/ios/EuroLeagueStatPredictor/Resources/predictions.json`

## Limitations

- The model knows nothing about injuries, rest decisions or lineup news.
- Home and away follow the schedule's listing, which isn't the real home court when a team plays at a neutral or borrowed venue.
- Only points, rebounds and assists are predicted.
- Gains over a simple average are small. The 2025-26 season was scored several times while the model was developed, so the 2026-27 games, which only cover part of the season, are the cleaner check.
- Single-game basketball stats are noisy, so the ranges are wide.

## Data

Box scores come from the public EuroLeague live API (`live.euroleague.net`) and the schedule from the public EuroLeague
feeds API. This is a personal project for learning and isn't affiliated with or endorsed by EuroLeague Basketball.
