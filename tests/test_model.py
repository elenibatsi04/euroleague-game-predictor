import pandas as pd

from src.model import FEATURE_SETS, validation_split


def test_no_same_game_columns_are_features():
    for features in FEATURE_SETS.values():
        assert not {"pts", "reb", "ast", "minutes", "is_starter", "pir"} & set(features)


def test_validation_is_later_than_training_and_only_e2024():
    df = pd.DataFrame({
        "season": ["E2024"] * 10 + ["E2025"],
        "game_date": pd.date_range("2024-10-01", periods=11),
        "prior_games": 5,
        "minutes_roll_10": 20.0,
    })
    train, valid = validation_split(df)
    assert train["game_date"].max() < valid["game_date"].min()
    assert set(train["season"]) | set(valid["season"]) == {"E2024"}
