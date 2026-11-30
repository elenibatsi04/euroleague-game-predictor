import numpy as np
import pandas as pd

from src.export import predict_all
from src.features import build_features


def test_export_has_one_row_per_player_game_stat():
    rng = np.random.default_rng(0)
    rows = [
        dict(season=s, game_code=i, game_date=pd.Timestamp(y, 10, 1) + pd.Timedelta(days=i),
             player_id=str(p), player=str(p), team="AB"[p % 2], opponent="BA"[p % 2],
             is_home=p % 2, minutes=22.0, pts=rng.poisson(9), reb=rng.poisson(3), ast=rng.poisson(2))
        for s, y in (("E2024", 2024), ("E2025", 2025)) for i in range(15) for p in range(10)
    ]
    out = predict_all(build_features(pd.DataFrame(rows)))
    assert set(out["season"]) == {"E2025"}
    assert not out.duplicated(["season", "game_code", "player_id", "stat"]).any()
    assert (out["p10"] <= out["p90"]).all()
