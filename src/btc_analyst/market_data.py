from __future__ import annotations

import json
import ssl
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd


BINANCE_FUTURES_BASE_URL = "https://fapi.binance.com"
INTERVAL_TO_MS = {
    "1m": 60_000,
    "3m": 180_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1h": 3_600_000,
    "2h": 7_200_000,
    "4h": 14_400_000,
    "6h": 21_600_000,
    "8h": 28_800_000,
    "12h": 43_200_000,
    "1d": 86_400_000,
}


@dataclass(frozen=True)
class BinanceLiquidityDataset:
    symbol: str
    klines_1h: pd.DataFrame
    klines_4h: pd.DataFrame
    klines_1d: pd.DataFrame
    funding: pd.DataFrame
    open_interest: pd.DataFrame
    taker_volume: pd.DataFrame


def _request_json(path: str, params: dict[str, Any]) -> Any:
    query = urlencode({key: value for key, value in params.items() if value is not None})
    url = f"{BINANCE_FUTURES_BASE_URL}{path}?{query}"
    context = ssl.create_default_context()
    try:
        import certifi

        context.load_verify_locations(certifi.where())
    except ImportError:
        pass

    with urlopen(url, timeout=20, context=context) as response:
        return json.loads(response.read().decode("utf-8"))


def _datetime_to_ms(value: str | None) -> int | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp() * 1000)


def _normalize_klines(rows: list[list[Any]]) -> pd.DataFrame:
    columns = [
        "OpenTime",
        "Open",
        "High",
        "Low",
        "Close",
        "Volume",
        "CloseTime",
        "QuoteAssetVolume",
        "NumberOfTrades",
        "TakerBuyBaseVolume",
        "TakerBuyQuoteVolume",
        "Ignore",
    ]
    frame = pd.DataFrame(rows, columns=columns)
    numeric_columns = [
        "Open",
        "High",
        "Low",
        "Close",
        "Volume",
        "QuoteAssetVolume",
        "NumberOfTrades",
        "TakerBuyBaseVolume",
        "TakerBuyQuoteVolume",
    ]
    for column in numeric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["Date"] = pd.to_datetime(frame["OpenTime"], unit="ms", utc=True)
    frame["CloseDate"] = pd.to_datetime(frame["CloseTime"], unit="ms", utc=True)
    return frame[
        [
            "Date",
            "CloseDate",
            "Open",
            "High",
            "Low",
            "Close",
            "Volume",
            "QuoteAssetVolume",
            "NumberOfTrades",
            "TakerBuyBaseVolume",
            "TakerBuyQuoteVolume",
        ]
    ].sort_values("Date").reset_index(drop=True)


def fetch_binance_futures_klines(
    symbol: str,
    interval: str,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 1_500,
) -> pd.DataFrame:
    if interval not in INTERVAL_TO_MS:
        raise ValueError(f"Unsupported interval: {interval}")

    rows: list[list[Any]] = []
    start_ms = _datetime_to_ms(start_date)
    end_ms = _datetime_to_ms(end_date)
    current_start = start_ms

    while True:
        payload = _request_json(
            "/fapi/v1/klines",
            {
                "symbol": symbol,
                "interval": interval,
                "startTime": current_start,
                "endTime": end_ms,
                "limit": limit,
            },
        )
        if not payload:
            break

        batch = list(payload)
        rows.extend(batch)
        if len(batch) < limit:
            break

        next_open_time = int(batch[-1][0]) + INTERVAL_TO_MS[interval]
        if current_start is not None and next_open_time <= current_start:
            break
        current_start = next_open_time
        if end_ms is not None and current_start > end_ms:
            break

    if not rows:
        raise ValueError(f"No kline data returned for {symbol} {interval}")
    return _normalize_klines(rows)


def fetch_binance_funding_history(symbol: str, limit: int = 200) -> pd.DataFrame:
    payload = _request_json("/fapi/v1/fundingRate", {"symbol": symbol, "limit": limit})
    frame = pd.DataFrame(payload)
    if frame.empty:
        return frame
    frame["fundingRate"] = pd.to_numeric(frame["fundingRate"], errors="coerce")
    frame["fundingTime"] = pd.to_datetime(frame["fundingTime"], unit="ms", utc=True)
    return frame.sort_values("fundingTime").reset_index(drop=True)


def fetch_binance_open_interest_history(symbol: str, period: str = "1h", limit: int = 200) -> pd.DataFrame:
    payload = _request_json(
        "/futures/data/openInterestHist",
        {"symbol": symbol, "period": period, "limit": limit},
    )
    frame = pd.DataFrame(payload)
    if frame.empty:
        return frame
    numeric_columns = ["sumOpenInterest", "sumOpenInterestValue", "CMCCirculatingSupply"]
    for column in numeric_columns:
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], unit="ms", utc=True)
    return frame.sort_values("timestamp").reset_index(drop=True)


def fetch_binance_taker_volume(symbol: str, period: str = "1h", limit: int = 200) -> pd.DataFrame:
    payload = _request_json(
        "/futures/data/takerlongshortRatio",
        {"symbol": symbol, "period": period, "limit": limit, "contractType": "PERPETUAL"},
    )
    frame = pd.DataFrame(payload)
    if frame.empty:
        return frame
    numeric_columns = ["buySellRatio", "buyVol", "sellVol"]
    for column in numeric_columns:
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], unit="ms", utc=True)
    return frame.sort_values("timestamp").reset_index(drop=True)


def fetch_binance_liquidity_dataset(
    symbol: str = "BTCUSDT",
    start_date: str = "2025-01-01",
) -> BinanceLiquidityDataset:
    return BinanceLiquidityDataset(
        symbol=symbol,
        klines_1h=fetch_binance_futures_klines(symbol=symbol, interval="1h", start_date=start_date),
        klines_4h=fetch_binance_futures_klines(symbol=symbol, interval="4h", start_date=start_date),
        klines_1d=fetch_binance_futures_klines(symbol=symbol, interval="1d", start_date=start_date),
        funding=fetch_binance_funding_history(symbol=symbol),
        open_interest=fetch_binance_open_interest_history(symbol=symbol),
        taker_volume=fetch_binance_taker_volume(symbol=symbol),
    )
