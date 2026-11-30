"""Error of the last-10-games average: the number any model has to beat.

    python -m src.baseline
"""
from .features import TARGETS, build_features, load_games, rotation_rows


def baseline_mae(df, season: str) -> dict:
    rows = rotation_rows(df)
    rows = rows[rows["season"] == season]
    return {t: float((rows[t] - rows[f"{t}_roll_10"]).abs().mean()) for t in TARGETS} | {"rows": len(rows)}


if __name__ == "__main__":
    result = baseline_mae(build_features(load_games()), "E2025")
    print(f"E2025, {result.pop('rows')} player-games")
    for target, mae in result.items():
        print(f"  {target}: MAE {mae:.3f}")
