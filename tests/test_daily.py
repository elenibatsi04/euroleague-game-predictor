import numpy as np
import pandas as pd

from src.daily import walk_forward
from src.features import build_features


def test_training_data_is_always_older_than_the_predicted_game():
    rng = np.random.default_rng(0)
    rows = [
        dict(season=s, game_code=i, game_date=pd.Timestamp(y, 10, 1) + pd.Timedelta(days=i),
             player_id=str(p), player=str(p), team="AB"[p % 2], opponent="BA"[p % 2],
             is_home=p % 2, minutes=22.0, pts=rng.poisson(9), reb=rng.poisson(3), ast=rng.poisson(2))
        for s, y, n in (("E2025", 2025, 15), ("E2026", 2026, 3)) for i in range(n) for p in range(10)
    ]
    out = walk_forward(build_features(pd.DataFrame(rows)))
    assert (out["trained_through"] < out["game_date"]).all()
    assert out["trained_through"].nunique() == 3
