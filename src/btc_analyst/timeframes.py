from __future__ import annotations

import pandas as pd


def ensure_datetime_index(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    normalized["Date"] = pd.to_datetime(normalized["Date"], utc=True)
    return normalized.sort_values("Date").set_index("Date")


def resample_ohlcv(frame: pd.DataFrame, rule: str) -> pd.DataFrame:
    indexed = ensure_datetime_index(frame)
    resampled = indexed.resample(rule).agg(
        {
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum",
        }
    )
    resampled = resampled.dropna().reset_index()
    return resampled


def latest_completed_row(frame: pd.DataFrame) -> pd.Series:
    if frame.empty:
        raise ValueError("Dataframe is empty.")
    return frame.sort_values("Date").iloc[-1]


def as_timeframe_map(klines_1h: pd.DataFrame, klines_4h: pd.DataFrame, klines_1d: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {
        "1h": klines_1h.sort_values("Date").reset_index(drop=True),
        "4h": klines_4h.sort_values("Date").reset_index(drop=True),
        "1d": klines_1d.sort_values("Date").reset_index(drop=True),
    }
