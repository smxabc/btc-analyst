from __future__ import annotations

from pathlib import Path

from btc_analyst.liquidity_signal import LiquiditySignalReport


def _fmt_pct(value: float) -> str:
    return f"{value:.2f}%"


def _fmt_prob(value: float) -> str:
    return f"{value * 100:.1f}%"


def _escape(value: object) -> str:
    text = str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _metric_card(label: str, value: str, tone: str = "neutral") -> str:
    return f"""
    <article class="metric-card tone-{tone}">
      <span class="metric-label">{_escape(label)}</span>
      <strong class="metric-value">{_escape(value)}</strong>
    </article>
    """


def _structure_card(timeframe: str, structure: dict) -> str:
    bias = structure["bias"]
    tone = "bull" if bias == "bullish" else "bear" if bias == "bearish" else "neutral"
    return f"""
    <article class="panel structure-card tone-{tone}">
      <div class="panel-eyebrow">{_escape(timeframe.upper())}</div>
      <h3>{_escape(bias.title())}</h3>
      <p>Score {structure['bias_score']:.3f}</p>
      <div class="structure-range">
        <span>{structure['range_low']:.2f}</span>
        <span>{structure['range_high']:.2f}</span>
      </div>
    </article>
    """


def _reason_list(reasons: list[str]) -> str:
    items = "\n".join(f"<li>{_escape(reason)}</li>" for reason in reasons)
    return f"<ul class=\"reason-list\">{items}</ul>"


def _liquidity_rows(levels: list[dict]) -> str:
    rows = []
    for level in levels:
        side_class = "upside" if level["side"] == "above" else "downside"
        rows.append(
            f"""
            <tr class="{side_class}">
              <td>{_escape(level['timeframe'])}</td>
              <td>{_escape(level['level_type'])}</td>
              <td>{level['price']:.2f}</td>
              <td>{_fmt_pct(level['distance_pct'])}</td>
              <td>{level['strength']:.2f}</td>
              <td>{'yes' if level['untouched'] else 'no'}</td>
            </tr>
            """
        )
    return "\n".join(rows)


def _horizon_cards(report: LiquiditySignalReport) -> str:
    cards = []
    for outlook in report.horizon_outlooks:
        tone = "bull" if outlook["direction"] == "long" else "bear"
        cards.append(
            f"""
            <article class="horizon-card tone-{tone}">
              <div class="panel-eyebrow">{_escape(outlook['label'])}</div>
              <h3>{_escape(outlook['direction'].title())} Bias</h3>
              <div class="horizon-price">{outlook['target_price']:.2f}</div>
              <div class="target-meta">
                zone {outlook['target_low']:.2f} - {outlook['target_high']:.2f}<br />
                move {_fmt_pct(outlook['expected_move_pct'])} · confidence {_fmt_prob(outlook['confidence'])}
              </div>
              <div class="mini-probability">
                <span>Main {_fmt_prob(outlook['direction_probability'])}</span>
                <span>Opposite {_fmt_prob(outlook['opposite_probability'])}</span>
              </div>
            </article>
            """
        )
    return "\n".join(cards)


def _timeline_rows(report: LiquiditySignalReport) -> str:
    rows = []
    current_price = report.current_price
    max_move = max(abs(outlook["target_price"] - current_price) for outlook in report.horizon_outlooks)
    max_move = max(max_move, current_price * 0.003)
    for outlook in report.horizon_outlooks:
        delta = outlook["target_price"] - current_price
        width = max(10.0, abs(delta) / max_move * 100)
        tone = "bull" if delta >= 0 else "bear"
        align = "flex-end" if delta >= 0 else "flex-start"
        rows.append(
            f"""
            <div class="timeline-row">
              <div class="timeline-label">
                <strong>{_escape(outlook['label'])}</strong>
                <span>{_escape(outlook['style'].replace('_', ' '))}</span>
              </div>
              <div class="timeline-track-shell" style="justify-content:{align};">
                <div class="timeline-track-fill {tone}" style="width:{width:.1f}%;">
                  <span>{outlook['target_price']:.2f} · {_fmt_pct(outlook['expected_move_pct'])}</span>
                </div>
              </div>
            </div>
            """
        )
    return "\n".join(rows)


def _plan_cards(report: LiquiditySignalReport) -> str:
    cards = []
    for plan in report.trading_plan:
        tone = "bull" if plan["direction"] == "long" else "bear"
        cards.append(
            f"""
            <article class="plan-card tone-{tone}">
              <div class="panel-eyebrow">{_escape(plan['label'])}</div>
              <h3>{_escape(plan['direction'].title())} Plan</h3>
              <p class="plan-thesis">{_escape(plan['thesis'])}</p>
              <div class="plan-grid">
                <div><span>Entry</span><strong>{plan['entry_zone_low']:.2f} - {plan['entry_zone_high']:.2f}</strong></div>
                <div><span>Target 1</span><strong>{plan['target_1']:.2f}</strong></div>
                <div><span>Target 2</span><strong>{plan['target_2']:.2f}</strong></div>
                <div><span>Invalidation</span><strong>{plan['invalidation']:.2f}</strong></div>
              </div>
              <div class="plan-note"><strong>Trigger:</strong> {_escape(plan['trigger'])}</div>
              <div class="plan-note"><strong>Confirm:</strong> {_escape(plan['confirmation'])}</div>
              <div class="plan-note"><strong>Context:</strong> {_escape(plan['notes'])}</div>
            </article>
            """
        )
    return "\n".join(cards)


def _fvg_rows(report: LiquiditySignalReport) -> str:
    blocks = []
    for timeframe in ("4h", "1d"):
        structure = report.structures.get(timeframe, {})
        gaps = structure.get("fair_value_gaps", [])
        content = []
        for gap in gaps[:3]:
            tone = "bull" if gap["direction"] == "bullish" else "bear"
            content.append(
                f"""
                <div class="fvg-chip tone-{tone}">
                  <span>{_escape(gap['direction'])}</span>
                  <strong>{gap['low']:.2f} - {gap['high']:.2f}</strong>
                  <small>mid {gap['midpoint']:.2f} · {'filled' if gap['filled'] else 'open'}</small>
                </div>
                """
            )
        if not content:
            content.append('<div class="fvg-empty">No recent FVG detected.</div>')
        blocks.append(
            f"""
            <article class="fvg-panel">
              <div class="panel-eyebrow">{timeframe.upper()}</div>
              <h3>{_escape(structure.get('structure_state', 'n/a').replace('_', ' ').title())}</h3>
              <div class="fvg-stack">
                {''.join(content)}
              </div>
            </article>
            """
        )
    return "\n".join(blocks)


def _ladder_rows(report: LiquiditySignalReport) -> str:
    current_price = report.current_price
    visible_levels = report.liquidity_levels[:8]
    max_distance = max(abs(level["distance_pct"]) for level in visible_levels) if visible_levels else 1.0
    max_distance = max(max_distance, 0.5)

    rows = []
    for level in sorted(visible_levels, key=lambda item: item["price"], reverse=True):
        distance = float(level["distance_pct"])
        width = max(8.0, (abs(distance) / max_distance) * 100)
        align = "flex-end" if level["side"] == "above" else "flex-start"
        tone = "bull" if level["side"] == "above" else "bear"
        marker = "Current Price" if abs(level["price"] - current_price) < 1e-9 else level["level_type"]
        rows.append(
            f"""
            <div class="ladder-row">
              <div class="ladder-price">{level['price']:.2f}</div>
              <div class="ladder-bar-shell {tone}" style="justify-content:{align};">
                <div class="ladder-bar" style="width:{width:.1f}%;">
                  <span>{_escape(marker)} · {level['timeframe']} · {_fmt_pct(distance)}</span>
                </div>
              </div>
            </div>
            """
        )

    current_width = 100
    current_row = f"""
    <div class="ladder-row current-price-row">
      <div class="ladder-price">{current_price:.2f}</div>
      <div class="ladder-bar-shell current" style="justify-content:center;">
        <div class="ladder-bar" style="width:{current_width:.1f}%;">
          <span>Current Price</span>
        </div>
      </div>
    </div>
    """
    return "\n".join([current_row] + rows)


def render_liquidity_dashboard_html(report: LiquiditySignalReport) -> str:
    direction_tone = "bull" if report.preferred_direction == "long" else "bear"
    probability_primary = report.primary_target["probability"] * 100
    probability_secondary = report.secondary_target["probability"] * 100
    probability_no_trade = report.no_trade_probability * 100
    structure_cards = "\n".join(
        _structure_card(timeframe, structure) for timeframe, structure in report.structures.items()
    )
    horizon_cards = _horizon_cards(report)
    timeline_rows = _timeline_rows(report)
    plan_cards = _plan_cards(report)
    fvg_rows = _fvg_rows(report)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_escape(report.symbol)} Liquidity Dashboard</title>
  <style>
    :root {{
      --bg: #f4efe7;
      --panel: rgba(255, 251, 246, 0.88);
      --ink: #1e1b18;
      --muted: #6c645a;
      --line: rgba(30, 27, 24, 0.08);
      --bull: #1f8f63;
      --bull-soft: #dcf4e8;
      --bear: #ba4d36;
      --bear-soft: #fae1da;
      --neutral: #b48d45;
      --neutral-soft: #f3e7cb;
      --shadow: 0 20px 60px rgba(53, 38, 23, 0.10);
      --radius: 24px;
      --radius-sm: 16px;
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(31, 143, 99, 0.12), transparent 35%),
        radial-gradient(circle at top right, rgba(186, 77, 54, 0.14), transparent 32%),
        linear-gradient(180deg, #f6f1e9 0%, #efe6db 100%);
    }}

    .shell {{
      max-width: 1280px;
      margin: 0 auto;
      padding: 32px 20px 56px;
    }}

    .hero {{
      display: grid;
      grid-template-columns: 1.3fr 0.9fr;
      gap: 20px;
      margin-bottom: 20px;
    }}

    .hero-panel,
    .panel {{
      background: var(--panel);
      backdrop-filter: blur(18px);
      border: 1px solid rgba(255, 255, 255, 0.55);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
    }}

    .hero-copy {{
      padding: 28px;
    }}

    .eyebrow {{
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 8px 14px;
      border-radius: 999px;
      font-size: 12px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      background: rgba(30, 27, 24, 0.06);
      color: var(--muted);
    }}

    h1 {{
      margin: 18px 0 10px;
      font-size: clamp(2.4rem, 5vw, 4.4rem);
      line-height: 0.95;
      letter-spacing: -0.05em;
    }}

    .hero-subtitle {{
      margin: 0;
      max-width: 60ch;
      color: var(--muted);
      line-height: 1.55;
      font-size: 1rem;
    }}

    .hero-direction {{
      padding: 24px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      overflow: hidden;
      position: relative;
    }}

    .hero-direction::after {{
      content: "";
      position: absolute;
      inset: auto -40px -60px auto;
      width: 180px;
      height: 180px;
      border-radius: 50%;
      background: {"rgba(31, 143, 99, 0.18)" if direction_tone == "bull" else "rgba(186, 77, 54, 0.18)"};
      filter: blur(8px);
    }}

    .signal-chip {{
      width: fit-content;
      padding: 10px 14px;
      border-radius: 999px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      font-size: 12px;
      background: {"var(--bull-soft)" if direction_tone == "bull" else "var(--bear-soft)"};
      color: {"var(--bull)" if direction_tone == "bull" else "var(--bear)"};
    }}

    .direction-value {{
      margin: 18px 0 8px;
      font-size: 3rem;
      line-height: 1;
    }}

    .direction-meta {{
      color: var(--muted);
      line-height: 1.5;
    }}

    .metric-grid {{
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 16px;
      margin: 20px 0;
    }}

    .metric-card {{
      padding: 18px;
      border-radius: var(--radius-sm);
      background: rgba(255,255,255,0.58);
      border: 1px solid var(--line);
    }}

    .metric-label {{
      display: block;
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.10em;
      margin-bottom: 10px;
    }}

    .metric-value {{
      font-size: 1.45rem;
      letter-spacing: -0.04em;
    }}

    .tone-bull {{
      box-shadow: inset 0 0 0 1px rgba(31, 143, 99, 0.12);
    }}

    .tone-bear {{
      box-shadow: inset 0 0 0 1px rgba(186, 77, 54, 0.12);
    }}

    .tone-neutral {{
      box-shadow: inset 0 0 0 1px rgba(180, 141, 69, 0.12);
    }}

    .dashboard-grid {{
      display: grid;
      grid-template-columns: 1.15fr 0.85fr;
      gap: 20px;
      align-items: start;
    }}

    .panel {{
      padding: 22px;
    }}

    .panel h2 {{
      margin: 4px 0 16px;
      font-size: 1.35rem;
      letter-spacing: -0.03em;
    }}

    .panel-eyebrow {{
      font-size: 12px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--muted);
    }}

    .probability-stack {{
      display: grid;
      gap: 12px;
    }}

    .probability-bar {{
      display: grid;
      gap: 6px;
    }}

    .probability-label {{
      display: flex;
      justify-content: space-between;
      gap: 14px;
      font-size: 0.96rem;
    }}

    .track {{
      width: 100%;
      height: 14px;
      border-radius: 999px;
      background: rgba(30, 27, 24, 0.08);
      overflow: hidden;
    }}

    .fill {{
      height: 100%;
      border-radius: 999px;
    }}

    .fill-bull {{
      background: linear-gradient(90deg, #63c59b 0%, #1f8f63 100%);
    }}

    .fill-bear {{
      background: linear-gradient(90deg, #e8886f 0%, #ba4d36 100%);
    }}

    .fill-neutral {{
      background: linear-gradient(90deg, #e5cb8d 0%, #b48d45 100%);
    }}

    .target-card-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
      margin-top: 18px;
    }}

    .target-card {{
      padding: 18px;
      border-radius: var(--radius-sm);
      background: rgba(255,255,255,0.7);
      border: 1px solid var(--line);
    }}

    .horizon-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}

    .horizon-card {{
      padding: 18px;
      border-radius: var(--radius-sm);
      background: rgba(255,255,255,0.72);
      border: 1px solid var(--line);
    }}

    .horizon-card h3 {{
      margin: 8px 0 10px;
      font-size: 1.15rem;
    }}

    .horizon-price {{
      font-size: 2rem;
      letter-spacing: -0.05em;
      margin-bottom: 8px;
    }}

    .mini-probability {{
      display: flex;
      justify-content: space-between;
      gap: 8px;
      color: var(--muted);
      font-size: 0.92rem;
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid var(--line);
    }}

    .timeline {{
      display: grid;
      gap: 14px;
    }}

    .timeline-row {{
      display: grid;
      grid-template-columns: 160px minmax(0, 1fr);
      gap: 14px;
      align-items: center;
    }}

    .timeline-label {{
      display: grid;
      gap: 4px;
    }}

    .timeline-label span {{
      color: var(--muted);
      font-size: 0.9rem;
    }}

    .timeline-track-shell {{
      display: flex;
      min-height: 44px;
      border-radius: 999px;
      background: rgba(30, 27, 24, 0.07);
      padding: 4px;
    }}

    .timeline-track-fill {{
      display: inline-flex;
      align-items: center;
      min-width: 150px;
      padding: 0 14px;
      border-radius: 999px;
      color: white;
      font-size: 0.92rem;
      white-space: nowrap;
    }}

    .timeline-track-fill.bull {{
      background: linear-gradient(90deg, #62c79a 0%, #1f8f63 100%);
    }}

    .timeline-track-fill.bear {{
      background: linear-gradient(90deg, #ea8f78 0%, #ba4d36 100%);
    }}

    .plan-stack {{
      display: grid;
      gap: 14px;
    }}

    .plan-card {{
      padding: 18px;
      border-radius: var(--radius-sm);
      background: rgba(255,255,255,0.72);
      border: 1px solid var(--line);
    }}

    .plan-card h3 {{
      margin: 8px 0 8px;
      font-size: 1.18rem;
    }}

    .plan-thesis {{
      margin: 0 0 14px;
      color: var(--muted);
      line-height: 1.5;
    }}

    .plan-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }}

    .plan-grid span {{
      display: block;
      color: var(--muted);
      font-size: 0.82rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 4px;
    }}

    .plan-grid strong {{
      font-size: 1rem;
    }}

    .plan-note {{
      color: var(--muted);
      line-height: 1.5;
      margin-top: 8px;
    }}

    .fvg-layout {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }}

    .fvg-panel {{
      padding: 16px;
      border-radius: var(--radius-sm);
      background: rgba(255,255,255,0.68);
      border: 1px solid var(--line);
    }}

    .fvg-panel h3 {{
      margin: 8px 0 12px;
      font-size: 1.15rem;
    }}

    .fvg-stack {{
      display: grid;
      gap: 10px;
    }}

    .fvg-chip {{
      display: grid;
      gap: 4px;
      padding: 12px;
      border-radius: 14px;
      background: rgba(30, 27, 24, 0.04);
    }}

    .fvg-chip span {{
      text-transform: uppercase;
      font-size: 0.75rem;
      letter-spacing: 0.10em;
      color: var(--muted);
    }}

    .fvg-chip small,
    .fvg-empty {{
      color: var(--muted);
    }}

    .target-card h3 {{
      margin: 8px 0 10px;
      font-size: 1.2rem;
    }}

    .target-meta {{
      color: var(--muted);
      font-size: 0.96rem;
      line-height: 1.55;
    }}

    .structure-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}

    .structure-card {{
      padding: 16px;
    }}

    .structure-card h3 {{
      margin: 10px 0 6px;
      font-size: 1.25rem;
    }}

    .structure-range {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      font-variant-numeric: tabular-nums;
      color: var(--muted);
      margin-top: 14px;
      padding-top: 14px;
      border-top: 1px solid var(--line);
    }}

    .reason-list {{
      margin: 0;
      padding-left: 18px;
      color: var(--muted);
      line-height: 1.6;
    }}

    .flow-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}

    .flow-item {{
      padding: 16px;
      border-radius: var(--radius-sm);
      background: rgba(255,255,255,0.65);
      border: 1px solid var(--line);
    }}

    .flow-item strong {{
      display: block;
      font-size: 1.35rem;
      margin-top: 10px;
    }}

    .ladder {{
      display: grid;
      gap: 10px;
    }}

    .ladder-row {{
      display: grid;
      grid-template-columns: 112px minmax(0, 1fr);
      gap: 12px;
      align-items: center;
    }}

    .ladder-price {{
      font-variant-numeric: tabular-nums;
      font-weight: 700;
      letter-spacing: -0.03em;
    }}

    .ladder-bar-shell {{
      display: flex;
      min-height: 42px;
      border-radius: 999px;
      background: rgba(30, 27, 24, 0.06);
      padding: 4px;
    }}

    .ladder-bar {{
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      padding: 0 14px;
      min-width: 120px;
      color: white;
      font-size: 0.92rem;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    .ladder-bar-shell.bull .ladder-bar {{
      background: linear-gradient(90deg, #5bbf95 0%, #1f8f63 100%);
    }}

    .ladder-bar-shell.bear .ladder-bar {{
      background: linear-gradient(90deg, #e57a64 0%, #ba4d36 100%);
    }}

    .ladder-bar-shell.current .ladder-bar {{
      justify-content: center;
      background: linear-gradient(90deg, #2e2a26 0%, #61574b 100%);
    }}

    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.95rem;
    }}

    th, td {{
      padding: 12px 10px;
      text-align: left;
      border-bottom: 1px solid var(--line);
    }}

    thead th {{
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.10em;
    }}

    tr.upside td:nth-child(2),
    tr.upside td:nth-child(3) {{
      color: var(--bull);
    }}

    tr.downside td:nth-child(2),
    tr.downside td:nth-child(3) {{
      color: var(--bear);
    }}

    .footer-note {{
      margin-top: 20px;
      color: var(--muted);
      font-size: 0.92rem;
    }}

    @media (max-width: 1040px) {{
      .hero,
      .dashboard-grid {{
        grid-template-columns: 1fr;
      }}

      .metric-grid,
      .structure-grid,
      .flow-grid,
      .horizon-grid,
      .target-card-grid,
      .fvg-layout {{
        grid-template-columns: 1fr 1fr;
      }}
    }}

    @media (max-width: 720px) {{
      .shell {{
        padding: 18px 14px 40px;
      }}

      .metric-grid,
      .structure-grid,
      .flow-grid,
      .horizon-grid,
      .target-card-grid,
      .fvg-layout,
      .plan-grid {{
        grid-template-columns: 1fr;
      }}

      .ladder-row {{
        grid-template-columns: 1fr;
      }}

      .timeline-row {{
        grid-template-columns: 1fr;
      }}

      .ladder-price {{
        margin-bottom: -4px;
      }}
    }}
  </style>
</head>
<body>
  <main class="shell">
    <section class="hero">
      <article class="hero-panel hero-copy">
        <span class="eyebrow">Liquidity Signal Dashboard</span>
        <h1>{_escape(report.symbol)}</h1>
        <p class="hero-subtitle">
          A daily multi-timeframe liquidity map that blends structure, flow and target probabilities into one visual readout.
          This view is generated from the latest report snapshot at {_escape(report.as_of)}.
        </p>
      </article>
      <article class="hero-panel hero-direction">
        <span class="signal-chip">{_escape(report.preferred_direction)}</span>
        <div>
          <div class="direction-value">{_escape(report.regime.replace("_", " ").title())}</div>
          <div class="direction-meta">
            Bias {_escape(report.daily_bias)} · confidence {_fmt_prob(report.confidence)}<br />
            current price {report.current_price:.2f} · invalidation {report.invalidation:.2f}
          </div>
        </div>
      </article>
    </section>

    <section class="metric-grid">
      {_metric_card("Current Price", f"{report.current_price:.2f}", "neutral")}
      {_metric_card("Primary Target", f"{report.primary_target['price']:.2f}", "bull" if report.preferred_direction == "long" else "bear")}
      {_metric_card("Secondary Target", f"{report.secondary_target['price']:.2f}", "bear" if report.preferred_direction == "long" else "bull")}
      {_metric_card("No-Trade", _fmt_prob(report.no_trade_probability), "neutral")}
      {_metric_card("As Of", report.as_of[:16].replace("T", " "), "neutral")}
    </section>

    <section class="dashboard-grid">
      <div class="dashboard-left">
        <article class="panel">
          <div class="panel-eyebrow">Decision Outlook</div>
          <h2>Most Likely Path By Time Window</h2>
          <div class="horizon-grid">
            {horizon_cards}
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Trading Plan</div>
          <h2>Highest-Probability Plan</h2>
          <div class="plan-stack">
            {plan_cards}
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Path Timeline</div>
          <h2>Expected Price Route</h2>
          <div class="timeline">
            {timeline_rows}
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Probability Map</div>
          <h2>Target Ranking</h2>
          <div class="probability-stack">
            <div class="probability-bar">
              <div class="probability-label">
                <span>Primary target · {report.primary_target['type']} · {report.primary_target['timeframe']}</span>
                <strong>{probability_primary:.1f}%</strong>
              </div>
              <div class="track"><div class="fill fill-{"bull" if report.preferred_direction == "long" else "bear"}" style="width:{probability_primary:.1f}%"></div></div>
            </div>
            <div class="probability-bar">
              <div class="probability-label">
                <span>Opposite target · {report.secondary_target['type']} · {report.secondary_target['timeframe']}</span>
                <strong>{probability_secondary:.1f}%</strong>
              </div>
              <div class="track"><div class="fill fill-{"bear" if report.preferred_direction == "long" else "bull"}" style="width:{probability_secondary:.1f}%"></div></div>
            </div>
            <div class="probability-bar">
              <div class="probability-label">
                <span>No-trade probability</span>
                <strong>{probability_no_trade:.1f}%</strong>
              </div>
              <div class="track"><div class="fill fill-neutral" style="width:{probability_no_trade:.1f}%"></div></div>
            </div>
          </div>

          <div class="target-card-grid">
            <article class="target-card">
              <div class="panel-eyebrow">Primary Target</div>
              <h3>{report.primary_target['price']:.2f}</h3>
              <div class="target-meta">
                {report.primary_target['type']} · {report.primary_target['timeframe']}<br />
                distance {_fmt_pct(report.primary_target['distance_pct'])} · probability {_fmt_prob(report.primary_target['probability'])}
              </div>
            </article>
            <article class="target-card">
              <div class="panel-eyebrow">Secondary Target</div>
              <h3>{report.secondary_target['price']:.2f}</h3>
              <div class="target-meta">
                {report.secondary_target['type']} · {report.secondary_target['timeframe']}<br />
                distance {_fmt_pct(report.secondary_target['distance_pct'])} · probability {_fmt_prob(report.secondary_target['probability'])}
              </div>
            </article>
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Liquidity Ladder</div>
          <h2>Nearest Pools Around Price</h2>
          <div class="ladder">
            {_ladder_rows(report)}
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Liquidity Table</div>
          <h2>Top Levels</h2>
          <table>
            <thead>
              <tr>
                <th>TF</th>
                <th>Level</th>
                <th>Price</th>
                <th>Distance</th>
                <th>Strength</th>
                <th>Untouched</th>
              </tr>
            </thead>
            <tbody>
              {_liquidity_rows(report.liquidity_levels)}
            </tbody>
          </table>
        </article>
      </div>

      <div class="dashboard-right">
        <article class="panel">
          <div class="panel-eyebrow">Multi-Timeframe</div>
          <h2>Structure Read</h2>
          <div class="structure-grid">
            {structure_cards}
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Fair Value Gaps</div>
          <h2>4H and 1D Imbalance Zones</h2>
          <div class="fvg-layout">
            {fvg_rows}
          </div>
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Why This Signal</div>
          <h2>Decision Reasons</h2>
          {_reason_list(report.reasons)}
        </article>

        <article class="panel">
          <div class="panel-eyebrow">Flow Context</div>
          <h2>Derivatives Pulse</h2>
          <div class="flow-grid">
            <article class="flow-item">
              <span class="panel-eyebrow">Funding</span>
              <strong>{report.flow['funding_rate']:.6f}</strong>
              <div>{_escape(report.flow['funding_trend'].replace("_", " "))}</div>
            </article>
            <article class="flow-item">
              <span class="panel-eyebrow">Open Interest</span>
              <strong>{_fmt_pct(report.flow['open_interest_change_pct'] * 100)}</strong>
              <div>recent change</div>
            </article>
            <article class="flow-item">
              <span class="panel-eyebrow">Taker Ratio</span>
              <strong>{report.flow['taker_buy_sell_ratio']:.3f}</strong>
              <div>{_escape(report.flow['taker_bias'].replace("_", " "))}</div>
            </article>
          </div>
        </article>
      </div>
    </section>

    <p class="footer-note">
      This dashboard is a decision-support view generated from the report engine in this repository. It is designed to surface structure, liquidity pools and probability-weighted targets quickly, not to replace manual risk management.
    </p>
  </main>
</body>
</html>
"""


def write_liquidity_dashboard(report: LiquiditySignalReport, output_path: Path) -> None:
    output_path.write_text(render_liquidity_dashboard_html(report), encoding="utf-8")
