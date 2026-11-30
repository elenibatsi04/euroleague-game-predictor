from src.model import FEATURES


def test_no_same_game_columns_are_features():
    assert not {"pts", "reb", "ast", "minutes", "is_starter", "pir"} & set(FEATURES)
