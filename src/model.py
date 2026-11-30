"""Quantile models, compared with two simple baselines.

    python -m src.model          # choose features using E2024 only
    python -m src.model --test   # then score the chosen set on E2025
"""
import argparse

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from .features import TARGETS, build_features, load_games, rotation_rows

QUANTILES = (0.1, 0.5, 0.9)
# Only things known before tip-off. is_starter is left out on purpose.
BASIC = (
    ["is_home", "days_rest"]
    + [f"{c}_roll_{w}" for c in TARGETS + ["minutes"] for w in (5, 10)]
    + [f"opp_{c}_allowed_10" for c in TARGETS]
)
LONG = [f"{c}_avg_all" for c in TARGETS + ["minutes"]]
RATES = [f"{c}_per_min_10" for c in TARGETS]
FEATURE_SETS = {
    "basic": BASIC,
    "basic+history": BASIC + LONG,
    "basic+rates": BASIC + RATES,
    "all": BASIC + LONG + RATES,
}


def score(train, test, features) -> dict:
    results = {}
    for target in TARGETS:
        preds = []
        for q in QUANTILES:
            model = HistGradientBoostingRegressor(
                loss="quantile", quantile=q, max_iter=200, learning_rate=0.03,
                max_leaf_nodes=15, min_samples_leaf=50, early_stopping=False, random_state=42,
            )
            model.fit(train[features], train[target])
            preds.append(model.predict(test[features]))
        low, mid, high = np.sort(np.column_stack(preds), axis=1).T
        y = test[target].to_numpy()
        results[target] = {
            "last10_mae": float(np.abs(y - test[f"{target}_roll_10"]).mean()),
            "all_games_mae": float(np.abs(y - test[f"{target}_avg_all"]).mean()),
            "model_mae": float(np.abs(y - mid).mean()),
            "coverage_80": float(((y >= low) & (y <= high)).mean()),
        }
    return results


def validation_split(df, share: float = 0.65):
    """Earlier part of E2024 for training, later part for choosing features."""
    rows = rotation_rows(df)
    rows = rows[rows["season"] == "E2024"]
    cutoff = rows["game_date"].quantile(share)
    return rows[rows["game_date"] <= cutoff], rows[rows["game_date"] > cutoff]


def choose_features(df):
    train, valid = validation_split(df)
    results = {name: score(train, valid, cols) for name, cols in FEATURE_SETS.items()}
    # Average model error relative to the last-10 baseline; lower is better
    ratios = {
        name: float(np.mean([r["model_mae"] / r["last10_mae"] for r in res.values()]))
        for name, res in results.items()
    }
    return min(ratios, key=ratios.get), ratios


def final_test(df, features) -> dict:
    rows = rotation_rows(df)
    return score(rows[rows["season"] == "E2024"], rows[rows["season"] == "E2025"], features)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="score the chosen set on E2025")
    args = ap.parse_args()

    df = build_features(load_games())
    best, ratios = choose_features(df)
    print("Validation on later E2024 (model MAE / last-10 MAE, below 1 beats it)")
    for name, ratio in ratios.items():
        print(f"  {name:14} {ratio:.4f}")
    print(f"Chosen: {best}")

    if args.test:
        print("\nE2025\ntarget  last10  all_games  model  coverage")
        for t, r in final_test(df, FEATURE_SETS[best]).items():
            print(f"{t:6}  {r['last10_mae']:6.3f}  {r['all_games_mae']:9.3f}  "
                  f"{r['model_mae']:5.3f}  {r['coverage_80']:.3f}")
