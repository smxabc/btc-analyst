# Liquidity Signalbot Blueprint

## Ziel

Ein taeglicher BTC-Liquidity-Signalbot soll:

- Multi-Timeframe-Liquiditaetszonen erkennen
- das naechste wahrscheinliche Ziel ausgeben
- Wahrscheinlichkeiten je Ziel strukturieren
- Preisstruktur, Orderflow-nahe Derivate-Daten und Marktregime kombinieren
- kostenlos oder weitgehend kostenlos mit oeffentlichen Datenquellen laufen

## Wichtige Realitaet vorab

Ein vollstaendig exaktes globales "Liquiditaets-Heatmap"-Bild ist kostenlos kaum verfuegbar, weil viele bekannte Heatmaps proprietaer sind. Der Bot sollte deshalb nicht behaupten, echte globale Liquiditaet perfekt zu kennen. Stattdessen sollte er drei Dinge kombinieren:

1. sichtbare Chart-Liquiditaet
2. boersenoeffentliche Derivate-Daten
3. ein probabilistisches Ranking moeglicher Ziele

Damit entsteht ein belastbares "estimated liquidity map"-System statt einer Scheinpraezision.

## Kostenlose Datenquellen

### Pflichtquellen

1. Binance USD-M Futures
   - Klines
   - Funding Rate History
   - Open Interest / Open Interest Statistics
   - Top Trader Long/Short Ratios
   - Taker Buy/Sell Volume
   - Liquidation WebSocket Stream

2. Bybit oder OKX als Zweitquelle
   - Preisabgleich
   - Open Interest
   - Funding
   - optional Long/Short-Metriken

3. Spot-Preise
   - Binance Spot oder Coinbase fuer Referenzpreis

### Nice-to-have

1. Hyperliquid
   - Funding
   - Open Interest
   - Impact Prices

2. Fear-and-Greed oder ETF-/Makro-Kontext
   - nicht fuer die erste Version noetig

## Kernidee des Bots

Der Bot soll nicht einfach "long" oder "short" sagen. Er soll taeglich so ausgeben:

- aktueller Marktstruktur-Kontext je Timeframe
- obere und untere Liquiditaetsziele
- Distanz zum Ziel in Prozent und ATR
- Wahrscheinlichkeit, welches Ziel zuerst angelaufen wird
- invalidation level
- Qualitaet des Signals

## Multi-Timeframe-Logik

### Timeframes

- 1D: Bias, uebergeordnete Struktur, Hauptliquiditaet
- 4H: operative Struktur und Zwischenziele
- 1H: Trigger, Timing, Entry-Zone

### Pro Timeframe zu erfassen

1. Trendstruktur
   - HH/HL oder LH/LL
   - Range oder Trend

2. Liquiditaetsobjekte
   - Swing Highs
   - Swing Lows
   - Equal Highs
   - Equal Lows
   - ungefillte Extrempunkte
   - Session High/Low
   - lokale Volumen-Cluster

3. Reaktionssignale
   - Sweep + Close Back Inside Range
   - Break of Structure
   - Change of Character
   - Displacement Candle

## Was als Liquiditaet modelliert wird

Jedes Ziel bekommt einen Level-Typ und ein Gewicht:

- `equal_highs`: sehr relevant fuer Buy-Side-Liquiditaet
- `equal_lows`: sehr relevant fuer Sell-Side-Liquiditaet
- `swing_high`: Standard-Liquiditaetsziel oberhalb
- `swing_low`: Standard-Liquiditaetsziel unterhalb
- `range_high` / `range_low`: wichtig im Seitwaertsmarkt
- `untouched_high` / `untouched_low`: hoeherer Score als bereits getestete Zonen
- `oi_cluster`: Preisbereich mit auffaelligem Open-Interest-Aufbau
- `liquidation_cluster_estimate`: aus Leverage-/Volatilitaetslogik geschaetzte Zwangsliquidationszone

## Wahrscheinlichkeitsmodell

Zuerst keine zu komplizierte KI. Version 1 sollte ein transparentes Score-Modell sein.

### Zielscore

Fuer jedes Kandidatenziel:

`target_score = liquidity_strength + structure_alignment + flow_alignment + distance_score + regime_score - conflict_penalty`

### Komponenten

1. `liquidity_strength`
   - Anzahl naher Sweeps
   - Gleichheit der Hochs/Tiefs
   - Untouched-Status
   - Reaktionshaeufigkeit

2. `structure_alignment`
   - passt das Ziel zum 1D-Bias?
   - liegt es in Richtung der 4H-Struktur?
   - bestaetigt 1H den Weg?

3. `flow_alignment`
   - steigendes OI in Trendrichtung
   - Funding-Extrem gegen ueberfuellte Seite
   - Taker-Imbalance
   - Long/Short-Ratio-Extrem

4. `distance_score`
   - kuerzerer Abstand erhoeht Trefferwahrscheinlichkeit
   - aber nur, wenn kein staerkeres Level dazwischen liegt

5. `regime_score`
   - Trendmarkt: externe Liquiditaet wird bevorzugt
   - Rangemarkt: Gegenkante der Range wird bevorzugt
   - High-volatility-Regime: erst nahe Pools, dann Expansion

6. `conflict_penalty`
   - starkes Gegensignal aus hoeherem Timeframe
   - mehrere ungesweepte Levels vor dem Ziel
   - schwache Bestaetigung im Orderflow

### Umrechnung in Wahrscheinlichkeit

Alle Zielscores werden pro Tag normalisiert:

`probability_i = exp(score_i) / sum(exp(all_scores))`

Ausgabe zusaetzlich:

- `first_target_probability`
- `opposite_target_probability`
- `no_trade_probability`

`no_trade_probability` steigt, wenn Struktur und Flow nicht zusammenpassen.

## Signalregeln fuer Version 1

### Bullishes Signal

- 1D neutral bis bullish
- 4H sweeped Sell-Side-Liquiditaet und reclaimed Struktur
- 1H zeigt Bullish CHoCH oder BOS
- naechstes Buy-Side-Liquidity-Ziel klar definiert
- OI/Funding sprechen nicht massiv gegen Long

### Bearishes Signal

- 1D neutral bis bearish
- 4H sweeped Buy-Side-Liquiditaet und faellt zurueck
- 1H zeigt Bearish CHoCH oder BOS
- naechstes Sell-Side-Liquidity-Ziel klar definiert
- OI/Funding sprechen nicht massiv gegen Short

### Kein Signal

- gleich starke obere und untere Pools
- widerspruechliche Timeframes
- zu grosse Distanz ohne Trigger
- News-/Volatilitaetsregime stoert Struktur

## Tagesoutput des Bots

Beispielstruktur:

```json
{
  "date": "2026-03-20",
  "asset": "BTCUSDT",
  "regime": "bullish_continuation",
  "daily_bias": "bullish",
  "current_price": 84250.0,
  "preferred_direction": "long",
  "primary_target": {
    "type": "equal_highs",
    "price": 85680.0,
    "distance_pct": 1.70,
    "probability": 0.61
  },
  "secondary_target": {
    "type": "swing_low",
    "price": 83120.0,
    "distance_pct": -1.34,
    "probability": 0.24
  },
  "no_trade_probability": 0.15,
  "invalidation": 83440.0,
  "confidence": 0.68,
  "reasons": [
    "4H sell-side sweep completed",
    "1H bullish structure shift confirmed",
    "nearest external buy-side liquidity above price",
    "funding elevated but not extreme"
  ]
}
```

## Empfohlene Architektur in diesem Repository

### Neue Module

- `src/btc_analyst/market_data.py`
  - Exchange-Clients fuer Binance, optional Bybit/OKX
  - REST + optional WebSocket ingestion

- `src/btc_analyst/timeframes.py`
  - Resampling und Synchronisierung von 1H, 4H, 1D

- `src/btc_analyst/liquidity.py`
  - Swing-Erkennung
  - Equal High/Low Detection
  - Untouched Level Tracking
  - Liquidity Pool Scoring

- `src/btc_analyst/structure.py`
  - BOS, CHoCH, Trendstate, Range Detection

- `src/btc_analyst/flow.py`
  - Funding, OI, taker imbalance, ratio features

- `src/btc_analyst/liquidity_signal.py`
  - Zielranking
  - Wahrscheinlichkeiten
  - Signalentscheidung

- `src/btc_analyst/daily_liquidity_report.py`
  - Markdown/JSON-Ausgabe fuer taegliche Analyse

### Pipeline-Erweiterung

Die bestehende Pipeline ist bereits gut fuer:

- Daten holen
- Features bauen
- Signale ausgeben
- Reports schreiben

Sinnvoll ist deshalb kein kompletter Neuaufbau, sondern eine zweite Analyse-Pipeline:

- bestehende Preisrichtungs-Pipeline bleibt bestehen
- neue Liquidity-Pipeline kommt parallel dazu
- spaeter koennen beide Scores kombiniert werden

## Empfohlene Build-Reihenfolge

### Phase 1

- Binance-Futures-Daten anbinden
- 1H, 4H, 1D OHLCV lokal speichern
- Funding, OI, taker volume als Zusatzdaten speichern
- erstes Daily JSON/Markdown erzeugen

### Phase 2

- Swing High/Low Detection
- Equal High/Low Detection
- Marktstruktur je Timeframe
- einfache Zielwahrscheinlichkeit ueber transparentes Score-Modell

### Phase 3

- echte Triggerlogik mit Sweep + CHoCH/BOS
- no-trade state
- Konfidenz-Scoring
- Ranking mehrerer Ziele

### Phase 4

- Backtest: welches Ziel wurde zuerst erreicht?
- Trefferquote je Signaltyp
- Kalibrierung der Wahrscheinlichkeiten

### Phase 5

- taeglicher Scheduler
- Telegram/Discord/Email Output
- Dashboard

## Backtest-Definition

Entscheidend ist nicht nur, ob Preis steigt oder faellt. Backtest fuer den Liquidity-Bot sollte messen:

1. Wurde das primaere Ziel zuerst erreicht?
2. Wurde vorher die Invalidation gerissen?
3. Wie lange dauerte der Move?
4. War das Ziel im Einklang mit hoeherem Timeframe?
5. Wie gut waren die Wahrscheinlichkeiten kalibriert?

## Praktisch beste erste Version

Die sinnvollste erste produktive Version ist:

- nur `BTCUSDT`
- nur Binance Futures als Hauptquelle
- Timeframes 1H, 4H, 1D
- Liquiditaetslevel aus Struktur plus OI/Funding-Bestaetigung
- taeglicher Report statt permanentes Intraday-Trading-System

Das reduziert Komplexitaet massiv und liefert trotzdem echten Mehrwert.

## Was ich konkret empfehlen wuerde

Fuer dieses Projekt ist die beste Route:

1. das aktuelle Repo von reiner Tagesrichtungsanalyse zu einem Zwei-System-Ansatz erweitern
2. zuerst einen taeglichen Liquidity-Report bauen, nicht sofort einen Live-Bot
3. Wahrscheinlichkeiten zuerst regelbasiert und transparent modellieren
4. spaeter mit echten Backtest-Ergebnissen die Gewichte datengetrieben kalibrieren

## Naechster sinnvoller Implementierungsschritt

Als direktes MVP:

1. Binance Futures Data Collector
2. Multi-Timeframe Resampling
3. Liquidity Level Detector
4. Daily Signal Report mit:
   - Bias
   - oberes Ziel
   - unteres Ziel
   - Wahrscheinlichkeit oben zuerst
   - Wahrscheinlichkeit unten zuerst
   - no-trade Wahrscheinlichkeit

Danach kann das bestehende Modellprojekt als Zusatzfilter dienen.
