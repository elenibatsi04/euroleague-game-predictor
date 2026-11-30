"""Write predictions next to actual results, one row per player, game and stat.

    python -m src.export      # writes outputs/predictions.csv

Each season is predicted by a model trained only on earlier seasons.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from .features import TARGETS, build_features, load_games, rotation_rows
from .ingest import ROOT
from .model import FEATURE_SETS, QUANTILES

FEATURES = FEATURE_SETS["basic+history"]  # chosen on E2024 validation
SPLITS = {"E2025": ["E2024"], "E2026": ["E2024", "E2025"]}
ID_COLS = ["season", "game_date", "game_code", "player_id", "player", "team", "opponent", "is_home"]


def predict_all(df) -> pd.DataFrame:
    rows = rotation_rows(df)
    frames = []
    for test_season, train_seasons in SPLITS.items():
        train = rows[rows["season"].isin(train_seasons)]
        test = rows[rows["season"] == test_season]
        if test.empty:
            continue
        for target in TARGETS:
            preds = []
            for q in QUANTILES:
                model = HistGradientBoostingRegressor(
                    loss="quantile", quantile=q, max_iter=200, learning_rate=0.03,
                    max_leaf_nodes=15, min_samples_leaf=50, early_stopping=False, random_state=42,
                )
                model.fit(train[FEATURES], train[target])
                preds.append(model.predict(test[FEATURES]))
            low, mid, high = np.sort(np.column_stack(preds), axis=1).T
            out = test[ID_COLS].copy()
            out["stat"] = target
            out["actual"] = test[target]
            out["p10"], out["p50"], out["p90"] = low.round(2), mid.round(2), high.round(2)
            out["last10_avg"] = test[f"{target}_roll_10"].round(2)
            out["model_error"] = (test[target] - mid).abs().round(2)
            out["baseline_error"] = (test[target] - test[f"{target}_roll_10"]).abs().round(2)
            out["in_range"] = ((test[target] >= low) & (test[target] <= high)).astype(int)
            frames.append(out)
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    result = predict_all(build_features(load_games()))
    path = ROOT / "outputs" / "predictions.csv"
    path.parent.mkdir(exist_ok=True)
    result.to_csv(path, index=False)
    print(f"Wrote {len(result):,} rows to {path}")
    print(result.groupby(["season", "stat"])[["model_error", "baseline_error", "in_range"]].mean().round(3))
