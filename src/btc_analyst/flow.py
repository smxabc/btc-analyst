from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd


@dataclass(frozen=True)
class FlowSnapshot:
    funding_rate: float
    funding_trend: str
    open_interest_value: float
    open_interest_change_pct: float
    taker_buy_sell_ratio: float
    taker_bias: str

    def to_dict(self) -> dict:
        return asdict(self)


def _latest_change_pct(series: pd.Series, periods_back: int = 6) -> float:
    cleaned = series.dropna().reset_index(drop=True)
    if len(cleaned) <= periods_back:
        return 0.0
    current = float(cleaned.iloc[-1])
    previous = float(cleaned.iloc[-1 - periods_back])
    if previous == 0:
        return 0.0
    return (current / previous) - 1


def compute_flow_snapshot(
    funding: pd.DataFrame,
    open_interest: pd.DataFrame,
    taker_volume: pd.DataFrame,
) -> FlowSnapshot:
    latest_funding = float(funding["fundingRate"].iloc[-1]) if not funding.empty else 0.0
    if latest_funding > 0.0001:
        funding_trend = "longs_paying"
    elif latest_funding < -0.0001:
        funding_trend = "shorts_paying"
    else:
        funding_trend = "balanced"

    if not open_interest.empty and "sumOpenInterestValue" in open_interest.columns:
        oi_series = open_interest["sumOpenInterestValue"]
    elif not open_interest.empty and "sumOpenInterest" in open_interest.columns:
        oi_series = open_interest["sumOpenInterest"]
    else:
        oi_series = pd.Series(dtype=float)

    open_interest_value = float(oi_series.iloc[-1]) if not oi_series.empty else 0.0
    open_interest_change_pct = round(_latest_change_pct(oi_series), 4)

    taker_ratio = float(taker_volume["buySellRatio"].iloc[-1]) if not taker_volume.empty else 1.0
    if taker_ratio > 1.03:
        taker_bias = "buyers_aggressive"
    elif taker_ratio < 0.97:
        taker_bias = "sellers_aggressive"
    else:
        taker_bias = "balanced"

    return FlowSnapshot(
        funding_rate=latest_funding,
        funding_trend=funding_trend,
        open_interest_value=open_interest_value,
        open_interest_change_pct=open_interest_change_pct,
        taker_buy_sell_ratio=taker_ratio,
        taker_bias=taker_bias,
    )
