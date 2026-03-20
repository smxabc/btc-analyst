from __future__ import annotations

import json
from pathlib import Path

from btc_analyst.liquidity_signal import LiquiditySignalReport


def write_liquidity_report(report: LiquiditySignalReport, json_path: Path, markdown_path: Path) -> None:
    json_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    markdown_path.write_text(render_liquidity_report_markdown(report), encoding="utf-8")


def render_liquidity_report_markdown(report: LiquiditySignalReport) -> str:
    lines = [
        "# Daily Liquidity Report",
        "",
        f"- Symbol: {report.symbol}",
        f"- As of: {report.as_of}",
        f"- Current Price: {report.current_price:.2f}",
        f"- Regime: {report.regime}",
        f"- Daily Bias: {report.daily_bias}",
        f"- Preferred Direction: {report.preferred_direction}",
        f"- Confidence: {report.confidence:.3f}",
        f"- No-Trade Probability: {report.no_trade_probability:.3f}",
        "",
        "## Targets",
        f"- Primary: {report.primary_target['type']} on {report.primary_target['timeframe']} at {report.primary_target['price']:.2f} ({report.primary_target['distance_pct']:.2f}%, p={report.primary_target['probability']:.3f})",
        f"- Secondary: {report.secondary_target['type']} on {report.secondary_target['timeframe']} at {report.secondary_target['price']:.2f} ({report.secondary_target['distance_pct']:.2f}%, p={report.secondary_target['probability']:.3f})",
        f"- Invalidation: {report.invalidation:.2f}",
        "",
        "## Horizon Outlooks",
    ]
    for outlook in report.horizon_outlooks:
        lines.append(
            f"- {outlook['label']}: {outlook['direction']} toward {outlook['target_price']:.2f} "
            f"(zone {outlook['target_low']:.2f}-{outlook['target_high']:.2f}, move {outlook['expected_move_pct']:.2f}%, "
            f"p={outlook['direction_probability']:.3f})"
        )

    lines.extend(
        [
            "",
        "## Trading Plan",
        ]
    )
    for plan in report.trading_plan:
        lines.append(
            f"- {plan['label']}: {plan['direction']} with entry zone {plan['entry_zone_low']:.2f}-{plan['entry_zone_high']:.2f}, "
            f"target 1 {plan['target_1']:.2f}, target 2 {plan['target_2']:.2f}, invalidation {plan['invalidation']:.2f}, "
            f"probability {plan['probability']:.3f}"
        )

    lines.extend(
        [
            "",
        "## Reasons",
        ]
    )
    for reason in report.reasons:
        lines.append(f"- {reason}")

    lines.extend(["", "## Structure"])
    for timeframe, structure in report.structures.items():
        lines.append(
            f"- {timeframe}: {structure['structure_state']} / {structure['market_condition']} "
            f"(score {structure['bias_score']:.3f}), range {structure['range_low']:.2f}-{structure['range_high']:.2f}, "
            f"position {structure['range_position_pct']:.1f}%"
        )
        if structure["fair_value_gaps"]:
            first_gap = structure["fair_value_gaps"][0]
            lines.append(
                f"- {timeframe} FVG: {first_gap['direction']} {first_gap['low']:.2f}-{first_gap['high']:.2f} "
                f"(filled={first_gap['filled']})"
            )

    lines.extend(
        [
            "",
            "## Flow",
            f"- Funding: {report.flow['funding_rate']:.6f} ({report.flow['funding_trend']})",
            f"- Open Interest Change: {report.flow['open_interest_change_pct']:.2%}",
            f"- Taker Buy/Sell Ratio: {report.flow['taker_buy_sell_ratio']:.3f} ({report.flow['taker_bias']})",
            "",
            "## Top Liquidity Levels",
        ]
    )
    for level in report.liquidity_levels:
        lines.append(
            f"- {level['timeframe']} {level['level_type']} at {level['price']:.2f} ({level['side']}, {level['distance_pct']:.2f}%, strength {level['strength']:.2f})"
        )
    return "\n".join(lines)
