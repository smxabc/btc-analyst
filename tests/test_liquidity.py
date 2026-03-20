import pandas as pd

from btc_analyst.liquidity import extract_liquidity_levels


def test_extract_liquidity_levels_detects_equal_highs_and_lows() -> None:
    rows = 30
    frame = pd.DataFrame(
        {
            "Date": pd.date_range("2026-01-01", periods=rows, freq="h", tz="UTC"),
            "Open": [100.0] * rows,
            "High": [
                101,
                102,
                104,
                108,
                103,
                102,
                104,
                108.05,
                103,
                102,
                101,
                100,
                99,
                98,
                97,
                96,
                95,
                94,
                95,
                96,
                97,
                98,
                99,
                100,
                101,
                102,
                103,
                104,
                105,
                106,
            ],
            "Low": [
                99,
                98,
                97,
                96,
                97,
                98,
                97,
                96.05,
                97,
                98,
                99,
                100,
                101,
                102,
                103,
                104,
                103,
                102,
                101,
                100,
                99,
                98,
                97,
                96.02,
                97,
                98,
                99,
                100,
                101,
                102,
            ],
            "Close": [
                100,
                101,
                103,
                104,
                102,
                101,
                103,
                104,
                102,
                101,
                100,
                99,
                98,
                97,
                96,
                95,
                94,
                95,
                96,
                97,
                98,
                99,
                100,
                101,
                102,
                103,
                104,
                105,
                106,
                105,
            ],
            "Volume": [1000] * rows,
        }
    )

    levels = extract_liquidity_levels(frame, timeframe="1h", swing_window=2)
    level_types = {level.level_type for level in levels}
    sides = {level.side for level in levels}

    assert "equal_highs" in level_types
    assert "equal_lows" in level_types
    assert "above" in sides
    assert "below" in sides
