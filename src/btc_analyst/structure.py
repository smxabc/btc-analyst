from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

import pandas as pd


@dataclass(frozen=True)
class FairValueGap:
    direction: Literal["bullish", "bearish"]
    low: float
    high: float
    midpoint: float
    age_bars: int
    filled: bool

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class StructureSummary:
    timeframe: str
    bias: str
    bias_score: float
    structure_state: str
    market_condition: str
    last_close: float
    sma_fast: float
    sma_slow: float
    range_high: float
    range_low: float
    range_position_pct: float
    recent_swing_high: float
    recent_swing_low: float
    fair_value_gaps: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)


def detect_fair_value_gaps(frame: pd.DataFrame, max_gaps: int = 3) -> list[FairValueGap]:
    ordered = frame.sort_values("Date").reset_index(drop=True)
    gaps: list[FairValueGap] = []
    if len(ordered) < 3:
        return gaps

    last_index = len(ordered) - 1
    for index in range(1, len(ordered) - 1):
        previous = ordered.iloc[index - 1]
        current = ordered.iloc[index]
        nxt = ordered.iloc[index + 1]

        if float(nxt["Low"]) > float(previous["High"]):
            low = float(previous["High"])
            high = float(nxt["Low"])
            filled = bool((ordered.iloc[index + 2 :]["Low"] <= high).any()) if index + 2 <= last_index else False
            gaps.append(
                FairValueGap(
                    direction="bullish",
                    low=round(low, 2),
                    high=round(high, 2),
                    midpoint=round((low + high) / 2, 2),
                    age_bars=last_index - index,
                    filled=filled,
                )
            )

        if float(nxt["High"]) < float(previous["Low"]):
            low = float(nxt["High"])
            high = float(previous["Low"])
            filled = bool((ordered.iloc[index + 2 :]["High"] >= low).any()) if index + 2 <= last_index else False
            gaps.append(
                FairValueGap(
                    direction="bearish",
                    low=round(low, 2),
                    high=round(high, 2),
                    midpoint=round((low + high) / 2, 2),
                    age_bars=last_index - index,
                    filled=filled,
                )
            )

    prioritized = sorted(gaps, key=lambda gap: (gap.filled, gap.age_bars, -abs(gap.high - gap.low)))
    return prioritized[:max_gaps]


def analyze_structure(frame: pd.DataFrame, timeframe: str) -> StructureSummary:
    ordered = frame.sort_values("Date").reset_index(drop=True).copy()
    ordered["sma_fast"] = ordered["Close"].rolling(5).mean()
    ordered["sma_slow"] = ordered["Close"].rolling(20).mean()
    latest = ordered.iloc[-1]
    recent = ordered.tail(20)
    recent_swings = ordered.tail(10)
    range_high = float(recent["High"].max())
    range_low = float(recent["Low"].min())
    range_span = max(range_high - range_low, 1e-9)
    range_position_pct = ((float(latest["Close"]) - range_low) / range_span) * 100

    price_vs_slow = float(latest["Close"] / latest["sma_slow"] - 1) if latest["sma_slow"] else 0.0
    fast_vs_slow = float(latest["sma_fast"] / latest["sma_slow"] - 1) if latest["sma_slow"] else 0.0
    score = max(-1.0, min(1.0, (price_vs_slow * 8) + (fast_vs_slow * 10)))

    if score >= 0.2:
        bias = "bullish"
    elif score <= -0.2:
        bias = "bearish"
    else:
        bias = "range"

    if bias == "bullish" and float(latest["Close"]) >= float(recent_swings["Close"].max()):
        structure_state = "bullish_continuation"
    elif bias == "bullish":
        structure_state = "bullish_pullback"
    elif bias == "bearish" and float(latest["Close"]) <= float(recent_swings["Close"].min()):
        structure_state = "bearish_continuation"
    elif bias == "bearish":
        structure_state = "bearish_retrace"
    else:
        structure_state = "range"

    if 35 <= range_position_pct <= 65 and abs(score) < 0.22:
        market_condition = "range"
    elif bias == "bullish":
        market_condition = "trend_up"
    elif bias == "bearish":
        market_condition = "trend_down"
    else:
        market_condition = "rotation"

    fair_value_gaps = [gap.to_dict() for gap in detect_fair_value_gaps(ordered)]

    return StructureSummary(
        timeframe=timeframe,
        bias=bias,
        bias_score=round(score, 3),
        structure_state=structure_state,
        market_condition=market_condition,
        last_close=float(latest["Close"]),
        sma_fast=float(latest["sma_fast"]),
        sma_slow=float(latest["sma_slow"]),
        range_high=range_high,
        range_low=range_low,
        range_position_pct=round(range_position_pct, 2),
        recent_swing_high=float(recent_swings["High"].max()),
        recent_swing_low=float(recent_swings["Low"].min()),
        fair_value_gaps=fair_value_gaps,
    )
