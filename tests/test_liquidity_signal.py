import pandas as pd

from btc_analyst.flow import compute_flow_snapshot
from btc_analyst.liquidity_signal import build_liquidity_signal_report


def _make_frame(freq: str, periods: int, multiplier: float) -> pd.DataFrame:
    base = [100 + (index * multiplier) for index in range(periods)]
    return pd.DataFrame(
        {
            "Date": pd.date_range("2026-01-01", periods=periods, freq=freq, tz="UTC"),
            "Open": base,
            "High": [value + 2 for value in base],
            "Low": [value - 2 for value in base],
            "Close": [value + (1 if index % 6 == 0 else 0) for index, value in enumerate(base)],
            "Volume": [1000 + (index * 25) for index in range(periods)],
        }
    )


def test_build_liquidity_signal_report_returns_probabilities() -> None:
    timeframes = {
        "1h": _make_frame("h", 80, 0.35),
        "4h": _make_frame("4h", 80, 0.8),
        "1d": _make_frame("D", 80, 2.0),
    }
    funding = pd.DataFrame(
        {
            "fundingTime": pd.date_range("2026-01-01", periods=10, freq="8h", tz="UTC"),
            "fundingRate": [0.00002, 0.00004, 0.00005, 0.00006, 0.00009, 0.00008, 0.0001, 0.00011, 0.00012, 0.00014],
        }
    )
    open_interest = pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=20, freq="h", tz="UTC"),
            "sumOpenInterestValue": [1_000_000 + (index * 50_000) for index in range(20)],
        }
    )
    taker = pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=20, freq="h", tz="UTC"),
            "buySellRatio": [1.02 + (index * 0.002) for index in range(20)],
        }
    )
    flow = compute_flow_snapshot(funding=funding, open_interest=open_interest, taker_volume=taker)

    report = build_liquidity_signal_report(symbol="BTCUSDT", timeframes=timeframes, flow=flow)
    total_probability = (
        report.primary_target["probability"]
        + report.secondary_target["probability"]
        + report.no_trade_probability
    )

    assert report.preferred_direction in {"long", "short"}
    assert report.primary_target["probability"] > 0
    assert report.secondary_target["probability"] > 0
    assert len(report.horizon_outlooks) == 3
    assert report.horizon_outlooks[0]["label"] == "Next 6 Hours"
    assert len(report.trading_plan) == 3
    assert "above_price" in report.liquidity_map
    assert "structure_state" in report.structures["4h"]
    assert 0.99 <= total_probability <= 1.01
    assert report.structures["1d"]["bias"] in {"bullish", "bearish", "range"}
