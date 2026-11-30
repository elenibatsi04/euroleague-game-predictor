"""Walk-forward: retrain before every E2026 game day on everything played earlier.

    python -m src.daily      # writes outputs/predictions_daily.csv
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from .export import FEATURES, ID_COLS
from .features import TARGETS, build_features, load_games, rotation_rows
from .ingest import ROOT
from .model import QUANTILES


def walk_forward(df, season: str = "E2026") -> pd.DataFrame:
    rows = rotation_rows(df)
    current = rows[rows["season"] == season]
    frames = []
    for day, test in current.groupby("game_date"):
        train = rows[rows["game_date"] < day]  # strictly earlier days only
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
            out["trained_through"] = train["game_date"].max()
            frames.append(out)
        print(f"{day.date()} done")
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    result = walk_forward(build_features(load_games()))
    path = ROOT / "outputs" / "predictions_daily.csv"
    path.parent.mkdir(exist_ok=True)
    result.to_csv(path, index=False)
    print(result.groupby("stat")[["model_error", "baseline_error", "in_range"]].mean().round(3))
