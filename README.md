# EuroLeague Game Predictor

Status: ingestion, features, baseline and first model. Dashboard is not built yet.

    pip install -r requirements.txt
    python -m pytest
    python -m src.ingest --probe E2025 1   # compare with the official box score first
    python -m src.ingest E2024 E2025 E2026

Retraining before each game day gave slightly lower error on 2026–27 games than training only on the two previous seasons. Compared with a last-10-games average, error was 2–6% lower

Baseline: `python -m src.baseline`. Model: `python -m src.model`, then `python -m src.model --test`. Ingestion uses only the standard library.

Export for Tableau: `python -m src.export`. Daily retraining: `python -m src.daily`.
