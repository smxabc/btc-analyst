from __future__ import annotations

from dataclasses import asdict, dataclass
from math import exp

import pandas as pd

from btc_analyst.flow import FlowSnapshot
from btc_analyst.liquidity import LiquidityLevel, extract_liquidity_levels
from btc_analyst.structure import StructureSummary, analyze_structure


@dataclass(frozen=True)
class LiquiditySignalReport:
    symbol: str
    as_of: str
    current_price: float
    regime: str
    daily_bias: str
    preferred_direction: str
    confidence: float
    no_trade_probability: float
    primary_target: dict
    secondary_target: dict
    horizon_outlooks: list[dict]
    liquidity_map: dict
    trading_plan: list[dict]
    invalidation: float
    reasons: list[str]
    structures: dict[str, dict]
    flow: dict
    liquidity_levels: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)


def _aggregate_bias(structures: dict[str, StructureSummary]) -> tuple[str, float]:
    weights = {"1d": 0.5, "4h": 0.3, "1h": 0.2}
    score = sum(structure.bias_score * weights[timeframe] for timeframe, structure in structures.items())
    if score >= 0.15:
        return "bullish", score
    if score <= -0.15:
        return "bearish", score
    return "neutral", score


def _flow_alignment(side: str, flow: FlowSnapshot) -> float:
    score = 0.0
    if side == "above":
        score += 0.5 if flow.taker_bias == "buyers_aggressive" else 0.0
        score += 0.35 if flow.open_interest_change_pct > 0.015 else 0.0
        score -= 0.25 if flow.funding_rate > 0.0004 else 0.0
    else:
        score += 0.5 if flow.taker_bias == "sellers_aggressive" else 0.0
        score += 0.35 if flow.open_interest_change_pct > 0.015 else 0.0
        score -= 0.25 if flow.funding_rate < -0.0004 else 0.0
    return score


def _structure_alignment(level: LiquidityLevel, daily_bias: str, structures: dict[str, StructureSummary]) -> float:
    score = 0.0
    if daily_bias == "bullish" and level.side == "above":
        score += 1.1
    if daily_bias == "bearish" and level.side == "below":
        score += 1.1
    if daily_bias == "neutral":
        score += 0.35

    timeframe_bias = structures[level.timeframe].bias
    if timeframe_bias == "bullish" and level.side == "above":
        score += 0.6
    if timeframe_bias == "bearish" and level.side == "below":
        score += 0.6
    if timeframe_bias == "range":
        score += 0.2
    return score


def _distance_score(level: LiquidityLevel) -> float:
    return max(0.0, 1.6 - (abs(level.distance_pct) / 2.75))


def _score_levels(
    levels: list[LiquidityLevel],
    structures: dict[str, StructureSummary],
    flow: FlowSnapshot,
    daily_bias: str,
) -> list[tuple[LiquidityLevel, float]]:
    scored: list[tuple[LiquidityLevel, float]] = []
    for level in levels:
        score = (
            level.strength
            + _structure_alignment(level, daily_bias=daily_bias, structures=structures)
            + _flow_alignment(level.side, flow)
            + _distance_score(level)
        )
        if level.level_type.startswith("equal_"):
            score += 0.5
        scored.append((level, round(score, 4)))
    return sorted(scored, key=lambda item: item[1], reverse=True)


def _softmax_pair(above_score: float, below_score: float, no_trade_score: float) -> tuple[float, float, float]:
    numerator_above = exp(above_score)
    numerator_below = exp(below_score)
    numerator_no_trade = exp(no_trade_score)
    total = numerator_above + numerator_below + numerator_no_trade
    return (
        numerator_above / total,
        numerator_below / total,
        numerator_no_trade / total,
    )


def _pick_level(scored_levels: list[tuple[LiquidityLevel, float]], side: str) -> tuple[LiquidityLevel, float]:
    for level, score in scored_levels:
        if level.side == side:
            return level, score
    raise ValueError(f"No liquidity level found for side {side}")


def _build_liquidity_map(levels: list[LiquidityLevel]) -> dict:
    above = sorted([level for level in levels if level.side == "above"], key=lambda item: abs(item.distance_pct))[:4]
    below = sorted([level for level in levels if level.side == "below"], key=lambda item: abs(item.distance_pct))[:4]
    return {
        "above_price": [level.to_dict() for level in above],
        "below_price": [level.to_dict() for level in below],
    }


def _best_fvg(structure: StructureSummary, preferred_direction: str) -> dict | None:
    desired = "bullish" if preferred_direction == "long" else "bearish"
    for gap in structure.fair_value_gaps:
        if gap["direction"] == desired and not gap["filled"]:
            return gap
    for gap in structure.fair_value_gaps:
        if not gap["filled"]:
            return gap
    return structure.fair_value_gaps[0] if structure.fair_value_gaps else None


def _build_trading_plan(
    current_price: float,
    preferred_direction: str,
    primary_level: LiquidityLevel,
    secondary_level: LiquidityLevel,
    structures: dict[str, StructureSummary],
    flow: FlowSnapshot,
    horizon_outlooks: list[dict],
    invalidation: float,
) -> list[dict]:
    structure_4h = structures["4h"]
    structure_1d = structures["1d"]
    chosen_fvg = _best_fvg(structure_4h, preferred_direction) or _best_fvg(structure_1d, preferred_direction)
    trigger = (
        f"wait for reaction inside {chosen_fvg['direction']} FVG {chosen_fvg['low']:.2f}-{chosen_fvg['high']:.2f}"
        if chosen_fvg
        else f"watch for acceptance toward {primary_level.price:.2f}"
    )
    if preferred_direction == "long":
        confirmation = "bullish 1H reclaim and higher low after pullback"
    else:
        confirmation = "bearish 1H rejection and lower high after push up"

    plans = []
    labels = [
        ("Tonight", horizon_outlooks[0], "tactical"),
        ("Next Day", horizon_outlooks[1], "primary"),
        ("Next 2-3 Days", horizon_outlooks[2], "swing"),
    ]
    for label, outlook, style in labels:
        plans.append(
            {
                "label": label,
                "style": style,
                "direction": preferred_direction,
                "thesis": (
                    f"{structure_1d.structure_state} on 1D with {structure_4h.structure_state} on 4H; "
                    f"market condition is {structure_4h.market_condition}."
                ),
                "trigger": trigger,
                "confirmation": confirmation,
                "entry_zone_low": chosen_fvg["low"] if chosen_fvg else min(current_price, primary_level.price),
                "entry_zone_high": chosen_fvg["high"] if chosen_fvg else max(current_price, primary_level.price),
                "target_1": outlook["target_price"],
                "target_2": primary_level.price,
                "invalidation": invalidation,
                "risk_reference": secondary_level.price,
                "probability": outlook["direction_probability"],
                "notes": (
                    f"Taker flow is {flow.taker_bias}; funding is {flow.funding_trend}; "
                    f"closest opposite liquidity sits at {secondary_level.price:.2f}."
                ),
            }
        )
    return plans


def _estimate_horizon_target(
    preferred_direction: str,
    current_price: float,
    preferred_level: LiquidityLevel,
    opposite_level: LiquidityLevel,
    preferred_probability: float,
    opposite_probability: float,
    no_trade_probability: float,
) -> list[dict]:
    horizons = [
        {"label": "Next 6 Hours", "hours": 6, "reach_factor": 0.35, "base_weight": 0.92},
        {"label": "Next 24 Hours", "hours": 24, "reach_factor": 0.72, "base_weight": 1.0},
        {"label": "Next 3 Days", "hours": 72, "reach_factor": 1.0, "base_weight": 1.08},
    ]
    direction_multiplier = 1 if preferred_direction == "long" else -1
    absolute_move = abs(preferred_level.price - current_price)
    partial_move = absolute_move * 0.55

    outlooks: list[dict] = []
    for horizon in horizons:
        if horizon["hours"] <= 6:
            target_price = current_price + (direction_multiplier * partial_move)
            timeframe_bias = "intraday"
            direction_probability = min(0.94, preferred_probability * horizon["base_weight"])
        elif horizon["hours"] <= 24:
            target_price = current_price + (direction_multiplier * absolute_move * horizon["reach_factor"])
            timeframe_bias = "day_setup"
            direction_probability = min(0.96, preferred_probability * horizon["base_weight"])
        else:
            target_price = preferred_level.price
            timeframe_bias = "swing_window"
            direction_probability = min(0.97, preferred_probability * horizon["base_weight"])

        opposite_risk = min(0.95, opposite_probability * (0.85 if horizon["hours"] <= 6 else 1.0))
        hold_risk = min(0.95, no_trade_probability * (1.2 if horizon["hours"] <= 6 else 1.0))
        expected_move_pct = ((target_price / current_price) - 1) * 100
        confidence = max(direction_probability - max(opposite_risk, hold_risk), 0.0)

        target_low = target_price * (0.998 if preferred_direction == "long" else 1.002)
        target_high = target_price * (1.002 if preferred_direction == "long" else 0.998)
        target_low, target_high = sorted([target_low, target_high])

        outlooks.append(
            {
                "label": horizon["label"],
                "window_hours": horizon["hours"],
                "style": timeframe_bias,
                "direction": preferred_direction,
                "direction_probability": round(direction_probability, 3),
                "opposite_probability": round(opposite_risk, 3),
                "no_trade_probability": round(hold_risk, 3),
                "target_price": round(float(target_price), 2),
                "target_low": round(float(target_low), 2),
                "target_high": round(float(target_high), 2),
                "expected_move_pct": round(float(expected_move_pct), 3),
                "risk_level": opposite_level.price,
                "confidence": round(float(confidence), 3),
            }
        )
    return outlooks


def build_liquidity_signal_report(
    symbol: str,
    timeframes: dict[str, pd.DataFrame],
    flow: FlowSnapshot,
) -> LiquiditySignalReport:
    structures = {
        timeframe: analyze_structure(frame, timeframe=timeframe) for timeframe, frame in timeframes.items()
    }
    daily_bias, aggregate_score = _aggregate_bias(structures)

    all_levels: list[LiquidityLevel] = []
    for timeframe, frame in timeframes.items():
        all_levels.extend(extract_liquidity_levels(frame, timeframe=timeframe))
    if not all_levels:
        raise ValueError("No liquidity levels detected.")

    scored_levels = _score_levels(all_levels, structures=structures, flow=flow, daily_bias=daily_bias)
    above_level, above_score = _pick_level(scored_levels, "above")
    below_level, below_score = _pick_level(scored_levels, "below")

    disagreement = len({summary.bias for summary in structures.values()}) > 1
    no_trade_score = 1.4 if disagreement else 0.4
    no_trade_score += 0.5 if abs(aggregate_score) < 0.12 else 0.0
    no_trade_score += 0.35 if flow.taker_bias == "balanced" else 0.0

    prob_above, prob_below, prob_no_trade = _softmax_pair(above_score, below_score, no_trade_score)
    preferred_direction = "long" if prob_above >= prob_below else "short"
    primary_level = above_level if preferred_direction == "long" else below_level
    primary_probability = prob_above if preferred_direction == "long" else prob_below
    secondary_level = below_level if preferred_direction == "long" else above_level
    secondary_probability = prob_below if preferred_direction == "long" else prob_above
    horizon_outlooks = _estimate_horizon_target(
        preferred_direction=preferred_direction,
        current_price=float(timeframes["1h"]["Close"].iloc[-1]),
        preferred_level=primary_level,
        opposite_level=secondary_level,
        preferred_probability=primary_probability,
        opposite_probability=secondary_probability,
        no_trade_probability=prob_no_trade,
    )
    liquidity_map = _build_liquidity_map(all_levels)

    if preferred_direction == "long":
        invalidation = round(float(structures["4h"].range_low), 2)
    else:
        invalidation = round(float(structures["4h"].range_high), 2)
    trading_plan = _build_trading_plan(
        current_price=float(timeframes["1h"]["Close"].iloc[-1]),
        preferred_direction=preferred_direction,
        primary_level=primary_level,
        secondary_level=secondary_level,
        structures=structures,
        flow=flow,
        horizon_outlooks=horizon_outlooks,
        invalidation=invalidation,
    )

    reasons = [
        f"1D structure is {structures['1d'].structure_state} with score {structures['1d'].bias_score:.2f}.",
        f"4H structure is {structures['4h'].structure_state}; 1H structure is {structures['1h'].structure_state}.",
        f"Open interest change over the recent sample is {flow.open_interest_change_pct:.2%}.",
        f"Taker flow is {flow.taker_bias} and funding is {flow.funding_trend}.",
        f"Closest preferred liquidity sits at {primary_level.price:.2f} ({primary_level.level_type}, {primary_level.timeframe}).",
    ]
    regime = f"{daily_bias}_{'continuation' if abs(aggregate_score) >= 0.2 else 'balance'}"
    current_price = float(timeframes["1h"]["Close"].iloc[-1])

    return LiquiditySignalReport(
        symbol=symbol,
        as_of=pd.Timestamp(timeframes["1h"]["Date"].iloc[-1]).isoformat(),
        current_price=round(current_price, 2),
        regime=regime,
        daily_bias=daily_bias,
        preferred_direction=preferred_direction,
        confidence=round(max(primary_probability - prob_no_trade, 0.0), 3),
        no_trade_probability=round(prob_no_trade, 3),
        primary_target={
            "type": primary_level.level_type,
            "timeframe": primary_level.timeframe,
            "price": primary_level.price,
            "distance_pct": primary_level.distance_pct,
            "probability": round(primary_probability, 3),
        },
        secondary_target={
            "type": secondary_level.level_type,
            "timeframe": secondary_level.timeframe,
            "price": secondary_level.price,
            "distance_pct": secondary_level.distance_pct,
            "probability": round(secondary_probability, 3),
        },
        horizon_outlooks=horizon_outlooks,
        liquidity_map=liquidity_map,
        trading_plan=trading_plan,
        invalidation=invalidation,
        reasons=reasons,
        structures={timeframe: summary.to_dict() for timeframe, summary in structures.items()},
        flow=flow.to_dict(),
        liquidity_levels=[level.to_dict() for level, _ in scored_levels[:10]],
    )
