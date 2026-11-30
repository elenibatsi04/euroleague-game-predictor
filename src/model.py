"""Quantile models: train on E2024, compare with the baseline on E2025.

    python -m src.model
"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from .features import TARGETS, build_features, load_games, rotation_rows

QUANTILES = (0.1, 0.5, 0.9)
# Only things known before tip-off. is_starter is left out on purpose.
FEATURES = (
    ["is_home", "days_rest"]
    + [f"{c}_roll_{w}" for c in TARGETS + ["minutes"] for w in (5, 10)]
    + [f"opp_{c}_allowed_10" for c in TARGETS]
)


def evaluate(df, train_season: str = "E2024", test_season: str = "E2025") -> dict:
    rows = rotation_rows(df)
    train = rows[rows["season"] == train_season]
    test = rows[rows["season"] == test_season]

    results = {}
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
        y = test[target].to_numpy()
        results[target] = {
            "baseline_mae": float(np.abs(y - test[f"{target}_roll_10"]).mean()),
            "model_mae": float(np.abs(y - mid).mean()),
            "coverage_80": float(((y >= low) & (y <= high)).mean()),
        }
    return results


if __name__ == "__main__":
    print("target  baseline  model  coverage (aim 0.80)")
    for target, r in evaluate(build_features(load_games())).items():
        print(f"{target:6}  {r['baseline_mae']:8.3f}  {r['model_mae']:5.3f}  {r['coverage_80']:.3f}")
