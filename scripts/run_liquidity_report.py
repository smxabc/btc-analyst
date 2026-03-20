from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from btc_analyst.config import ProjectPaths
from btc_analyst.daily_liquidity_report import write_liquidity_report
from btc_analyst.liquidity_dashboard import write_liquidity_dashboard
from btc_analyst.flow import compute_flow_snapshot
from btc_analyst.liquidity_signal import build_liquidity_signal_report
from btc_analyst.market_data import fetch_binance_liquidity_dataset
from btc_analyst.timeframes import as_timeframe_map


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a daily BTC liquidity report from free futures data.")
    parser.add_argument("--symbol", default="BTCUSDT", help="Binance futures symbol, for example BTCUSDT.")
    parser.add_argument(
        "--start-date",
        default="2025-01-01",
        help="ISO start date used for historical klines, for example 2025-01-01.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    paths = ProjectPaths.from_root(PROJECT_ROOT)
    paths.ensure()

    dataset = fetch_binance_liquidity_dataset(symbol=args.symbol, start_date=args.start_date)
    timeframe_map = as_timeframe_map(
        klines_1h=dataset.klines_1h,
        klines_4h=dataset.klines_4h,
        klines_1d=dataset.klines_1d,
    )
    flow = compute_flow_snapshot(
        funding=dataset.funding,
        open_interest=dataset.open_interest,
        taker_volume=dataset.taker_volume,
    )
    report = build_liquidity_signal_report(symbol=args.symbol, timeframes=timeframe_map, flow=flow)

    json_path = paths.liquidity_reports / f"{args.symbol.lower()}_daily_liquidity_report.json"
    markdown_path = paths.liquidity_reports / f"{args.symbol.lower()}_daily_liquidity_report.md"
    html_path = paths.liquidity_reports / f"{args.symbol.lower()}_daily_liquidity_dashboard.html"
    write_liquidity_report(report, json_path=json_path, markdown_path=markdown_path)
    write_liquidity_dashboard(report, output_path=html_path)
    print(json.dumps(report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
