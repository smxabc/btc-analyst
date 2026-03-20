from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd


TIMEFRAME_WEIGHTS = {"1d": 1.5, "4h": 1.0, "1h": 0.7}


@dataclass(frozen=True)
class LiquidityLevel:
    timeframe: str
    level_type: str
    side: str
    price: float
    strength: float
    distance_pct: float
    source_time: str
    untouched: bool

    def to_dict(self) -> dict:
        return asdict(self)


def _is_untouched_high(frame: pd.DataFrame, index: int, price: float) -> bool:
    later = frame.iloc[index + 1 :]
    return bool(later.empty or (later["High"] < price).all())


def _is_untouched_low(frame: pd.DataFrame, index: int, price: float) -> bool:
    later = frame.iloc[index + 1 :]
    return bool(later.empty or (later["Low"] > price).all())


def _append_level(
    levels: list[LiquidityLevel],
    timeframe: str,
    level_type: str,
    side: str,
    price: float,
    current_price: float,
    source_time: pd.Timestamp,
    untouched: bool,
    base_strength: float,
) -> None:
    distance_pct = ((price / current_price) - 1) * 100
    if side == "above" and price <= current_price:
        return
    if side == "below" and price >= current_price:
        return
    strength = base_strength + TIMEFRAME_WEIGHTS.get(timeframe, 1.0) + (0.35 if untouched else 0.0)
    levels.append(
        LiquidityLevel(
            timeframe=timeframe,
            level_type=level_type,
            side=side,
            price=round(float(price), 2),
            strength=round(float(strength), 3),
            distance_pct=round(float(distance_pct), 3),
            source_time=source_time.isoformat(),
            untouched=untouched,
        )
    )


def extract_liquidity_levels(
    frame: pd.DataFrame,
    timeframe: str,
    swing_window: int = 3,
    max_levels_per_side: int = 6,
    equal_tolerance_pct: float = 0.0015,
) -> list[LiquidityLevel]:
    ordered = frame.sort_values("Date").reset_index(drop=True)
    if len(ordered) < (swing_window * 2) + 5:
        return []

    current_price = float(ordered["Close"].iloc[-1])
    levels: list[LiquidityLevel] = []
    swing_highs: list[tuple[int, float, pd.Timestamp]] = []
    swing_lows: list[tuple[int, float, pd.Timestamp]] = []

    for index in range(swing_window, len(ordered) - swing_window):
        window = ordered.iloc[index - swing_window : index + swing_window + 1]
        high = float(ordered.iloc[index]["High"])
        low = float(ordered.iloc[index]["Low"])
        timestamp = pd.Timestamp(ordered.iloc[index]["Date"])

        if high >= float(window["High"].max()):
            swing_highs.append((index, high, timestamp))
            _append_level(
                levels,
                timeframe=timeframe,
                level_type="swing_high",
                side="above",
                price=high,
                current_price=current_price,
                source_time=timestamp,
                untouched=_is_untouched_high(ordered, index, high),
                base_strength=1.0,
            )

        if low <= float(window["Low"].min()):
            swing_lows.append((index, low, timestamp))
            _append_level(
                levels,
                timeframe=timeframe,
                level_type="swing_low",
                side="below",
                price=low,
                current_price=current_price,
                source_time=timestamp,
                untouched=_is_untouched_low(ordered, index, low),
                base_strength=1.0,
            )

    for first, second in zip(swing_highs[:-1], swing_highs[1:]):
        _, first_price, first_time = first
        _, second_price, _ = second
        if abs(first_price - second_price) / max(first_price, 1) <= equal_tolerance_pct:
            _append_level(
                levels,
                timeframe=timeframe,
                level_type="equal_highs",
                side="above",
                price=max(first_price, second_price),
                current_price=current_price,
                source_time=first_time,
                untouched=True,
                base_strength=1.8,
            )

    for first, second in zip(swing_lows[:-1], swing_lows[1:]):
        _, first_price, first_time = first
        _, second_price, _ = second
        if abs(first_price - second_price) / max(first_price, 1) <= equal_tolerance_pct:
            _append_level(
                levels,
                timeframe=timeframe,
                level_type="equal_lows",
                side="below",
                price=min(first_price, second_price),
                current_price=current_price,
                source_time=first_time,
                untouched=True,
                base_strength=1.8,
            )

    if not any(level.side == "above" for level in levels):
        recent = ordered.tail(max(8, swing_window * 4))
        fallback_high = float(recent["High"].max())
        fallback_time = pd.Timestamp(recent.loc[recent["High"].idxmax(), "Date"])
        _append_level(
            levels,
            timeframe=timeframe,
            level_type="range_high",
            side="above",
            price=fallback_high,
            current_price=current_price,
            source_time=fallback_time,
            untouched=True,
            base_strength=0.9,
        )

    if not any(level.side == "below" for level in levels):
        recent = ordered.tail(max(8, swing_window * 4))
        fallback_low = float(recent["Low"].min())
        fallback_time = pd.Timestamp(recent.loc[recent["Low"].idxmin(), "Date"])
        _append_level(
            levels,
            timeframe=timeframe,
            level_type="range_low",
            side="below",
            price=fallback_low,
            current_price=current_price,
            source_time=fallback_time,
            untouched=True,
            base_strength=0.9,
        )

    deduplicated: dict[tuple[str, str, float], LiquidityLevel] = {}
    for level in levels:
        key = (level.timeframe, level.side, round(level.price, 2))
        previous = deduplicated.get(key)
        if previous is None or level.strength > previous.strength:
            deduplicated[key] = level

    ordered_levels = sorted(
        deduplicated.values(),
        key=lambda item: (item.side, abs(item.distance_pct), -item.strength),
    )
    result: list[LiquidityLevel] = []
    side_counts = {"above": 0, "below": 0}
    for level in ordered_levels:
        if side_counts[level.side] >= max_levels_per_side:
            continue
        result.append(level)
        side_counts[level.side] += 1
    return result
