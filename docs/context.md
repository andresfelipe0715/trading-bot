# BTCUSDT Trading Bot: System Report

---

## Architecture Overview

The bot is a **multi-timeframe discretionary trading system** that combines technical analysis, market structure awareness, and AI-driven decision making. It operates on Binance BTCUSDT across **two independent strategies** — Long-Term (Strategy A) and Short-Term (Strategy B) — each with its own signal generation, trade management, and log files.

---

## Core Components

### 1. Multi-Timeframe Analysis (`src/main.py`)
The bot simultaneously analyzes four timeframes:
- **Daily** - Macro structure and major S/R levels
- **4H** - Primary bias and signal generation
- **1H** - Confirmation layer
- **15M** - Entry trigger precision

### 2. Long-Term Signal Detection (Strategy A)
- **MACD Divergences** (`src/macd_divergence.py`) - Classic and hidden divergences detected across all timeframes
- **RSI Divergences** (`src/rsi_divergence.py`) - RSI-based divergence detection
- **Market Structure** (`src/market_structure.py`) - 200 SMA positioning, support/resistance level identification

### 3. Short-Term Signal Detection (Strategy B) (`src/short_term_signals.py`)
Scalping strategy on 1m-15m timeframes with three signal types:
- **EMA Crossover** — 9 EMA crosses 21 EMA (bullish/bearish crossover only, no momentum spam)
- **RSI OB/OS** — RSI < 30 (oversold = LONG) or RSI > 70 (overbought = SHORT)
- **Breakout** — Price breaks above 5-bar swing high or below 5-bar swing low

**Confluence scoring (ST):**
| Score | Decision |
|-------|----------|
| >= 6 + real CROSSOVER | LONG or SHORT |
| < 6 or no crossover | No signal |

Score weights: EMA crossover 1M (+2), 5M (+3); RSI OB/OS 1M (+1), 5M (+2); Breakout 1M (+2), 5M (+3)

**ST Trade Levels:** SL=0.15%, TP1=0.2%, TP2=0.4% (tightened from original 0.2%/0.3%/0.6%)
**Breakeven SL buffer:** 0.1% (not exact entry) — prevents candle wick stop-outs

### 4. AI Analysis (`src/gemini.py`) — Long-Term Only
MiniMax API provides discretionary reasoning on top of the score:
- Evaluates multi-timeframe alignment
- Checks previous cycle context for continuity
- Enforces structural rules (invalidations must be directionally correct)
- Output parsed for DECISION, ENTRY CONDITION, INVALIDATION, SIGNAL STATUS, CONFIDENCE

### 5. Confluence Scoring — Long-Term (`src/confluence.py`)
Every analysis cycle produces a **Confluence Score** (-100 to +100):
| Score | Decision |
|-------|----------|
| >= 5 | LONG |
| >= 3 | LEAN LONG |
| <= -3 | LEAN SHORT |
| <= -5 | SHORT |
| -3 to +3 | WAIT |

### 6. Trade Management (`src/trade_manager.py`)
| Component | Description |
|-----------|-------------|
| Stop Loss (LT) | 0.3% beyond nearest S/R, minimum 0.2% distance |
| TP1 (LT) | Nearest MEDIUM/STRONG level; moves SL to breakeven when hit |
| TP2 (LT) | Next level beyond TP1, capped at 15% distance |
| Risk Cap | Max 10% SL distance - trades rejected beyond this |
| Breakeven Move (LT) | Automatic SL → entry price when TP1 hit |
| ST Trade Levels | SL=0.15%, TP1=0.2%, TP2=0.4% |
| ST Breakeven | SL moves to entry × 0.999 / 1.001 (0.1% buffer) |

### 7. State Machine
```
IDLE → SIGNAL_PENDING → TRADE_ACTIVE → TRADE_CLOSED → IDLE
```
- **IDLE** - Scanning for setups
- **SIGNAL_PENDING** - Awaiting user confirmation via frontend (or auto-entry in backtest)
- **TRADE_ACTIVE** - Live position, no new signals generated
- **TRADE_CLOSED** - 2-minute cooldown before returning to IDLE

---

## System Safeguards

### Signal Validity Audit (every 15min cycle)
1. **Price Staleness** - Signal expires if price moves >1.0% from entry
2. **SL Breach** - Signal canceled if price hits SL level while pending
3. **Direction Change** - Signal canceled if score flips direction

### Circuit Breaker (`src/trade_manager.py`)
- Triggers at **15% drawdown** from peak equity
- Blocks new signals for **48 hours** in backtest mode
- Advisory-only in live mode (displayed but not enforced)

### 15-Minute Cycle
The bot loops every 15 minutes, checking:
- Pending signal validity
- Active trade exit conditions (SL, TP1, TP2)
- New signal generation
- Previous cycle performance

---

## Backtesting (`scripts/backtest_engine.py`)

### Strategy Selection
```bash
python scripts/backtest_engine.py -s lt    # Long-term only
python scripts/backtest_engine.py -s st    # Short-term only
python scripts/backtest_engine.py -s all   # Both strategies (default)
```

### Mode Selection
```bash
python scripts/backtest_engine.py -m live      # Replicates real-time behavior (recommended)
python scripts/backtest_engine.py -m backtest  # Legacy: same-candle TP2 allowed
```

### Date Range
```bash
python scripts/backtest_engine.py -s st --start 2026-01-01 --end 2026-03-28
```

### Data Fetching (Short-Term)
Binance free API only retains ~1-2 months of 1m/5m data. The backtest engine fetches fresh 1m/5m data from Binance (last 60 days) automatically when running ST. LT uses pre-downloaded historical CSVs.

### Log Files (logs/)
**Long-Term:**
- `backtest_log.csv` — LT backtest trades
- `backtest_log_live_lt.csv` — LT live/backtest trades
- `signal_log_lt.csv` — LT signal log
- `paper_balance_long.json` — LT paper balance

**Short-Term:**
- `backtest_log_short_term.csv` — ST backtest trades
- `backtest_log_live_st.csv` — ST live trades
- `signal_log_st.csv` — ST signal log
- `paper_balance_short.json` — ST paper balance

### Backtest Rules
- No lookahead bias
- Multi-timeframe alignment per cycle
- Deterministic (same data = same results)
- Supports SL, TP1, TP2, breakeven moves
- Circuit breaker enforced in backtest mode

---

## Paper Trading

Paper trading simulates real-money trading for both live and backtest modes using a **$100 starting balance** per strategy. Each strategy maintains an independent paper balance.

### Balance Tracking
| File | Purpose |
|------|---------|
| `logs/paper_balance.json` | Live mode paper balance (general) |
| `logs/paper_balance_long.json` | LT paper balance |
| `logs/paper_balance_short.json` | ST paper balance |
| `logs/paper_balance_backtest.json` | Backtest combined (legacy) |

**P&L Calculation:**
- P&L % from trade is applied to current balance: `balance += balance × (pnl_pct / 100)`
- Peak balance tracked separately

### Features
- Track entry price, exit price, SL, TP1, TP2, P&L per trade
- Cumulative balance updated after each trade closes
- Balance exposed in frontend sidebar
- Paper balance persists between bot restarts

### Reset Paper Balance
```bash
# Live mode reset (all strategies)
rm logs/paper_balance.json

# Long-term reset
rm logs/paper_balance_long.json

# Short-term reset
rm logs/paper_balance_short.json

# Backtest reset
rm logs/paper_balance_long.json logs/paper_balance_short.json
```

---

## Frontend (`frontend/`)
React-based dashboard showing:
- Current price and bot state
- Confluence score and signals
- Pending and active trade setups
- AI analysis output
- Trade history and P&L

---

## API Server (`src/api.py`)
FastAPI server with endpoints:
- `GET /api/state` - Current bot state, trade, signals
- `POST /api/trade/take` - Confirm pending signal
- `POST /api/trade/skip` - Skip pending signal
- `POST /api/trade/close` - Manually close active trade

---

## Stability Patch (Latest)

### AI Reliability (`gemini.py`)
- **Fallback decision** via `get_decision(score)` when AI fails
- **Retries**: 3 attempts with exponential backoff (1s → 2s → 4s)
- **Retry triggers**: APITimeoutError, RateLimitError, NewConnectionError, ConnectTimeoutError, ConnectionError
- **Input safety**: score and reasons validated before fallback construction
- **None content guard**: API responses with None content trigger fallback

### Guarantees
- `analyze_signals()` **always returns a string** (never None, never raises)
- Bot **never skips a decision cycle** due to AI failure
- Bot **recovers automatically** from API issues

---

## File Structure

```
trading-bot/
├── src/
│   ├── main.py              # Core bot loop
│   ├── confluence.py        # LT scoring + get_decision()
│   ├── gemini.py           # AI analysis (MiniMax) + retry/fallback
│   ├── trade_manager.py    # Trade state, logging, circuit breaker
│   ├── indicators.py       # RSI, MACD, volume calculations
│   ├── macd_divergence.py  # LT MACD divergences
│   ├── rsi_divergence.py   # LT RSI divergences
│   ├── market_structure.py  # LT market structure
│   ├── signal_processor.py  # LT signal processing
│   ├── data.py             # Binance OHLCV fetch
│   ├── short_term_signals.py # ST signal generation (EMA crossover, RSI, breakout)
│   ├── api.py              # FastAPI server
│   └── ollama_ai.py       # Ollama (legacy, unused)
├── scripts/
│   ├── backtest_engine.py   # Backtest runner (supports -s lt/st/all)
│   ├── backtest_summary.py  # Performance summary
│   └── fetch_historical_data.py
├── utils/
├── data/                    # Historical OHLCV CSVs
├── logs/
│   ├── backtest_log.csv
│   ├── backtest_log_live_lt.csv   # LT live trades
│   ├── backtest_log_live_st.csv   # ST live trades
│   ├── backtest_log_short_term.csv # ST backtest trades
│   ├── signal_log_lt.csv
│   ├── signal_log_st.csv
│   ├── paper_balance.json
│   ├── paper_balance_long.json     # LT paper balance
│   ├── paper_balance_short.json    # ST paper balance
│   └── ...
├── docs/
├── frontend/
├── requirements.txt
└── .env
```

---

## Operating the Bot

```bash
# === LIVE TRADING (pick one strategy) ===

# Live: Long-Term strategy only
python src/main.py -s lt

# Live: Short-Term strategy only
python src/main.py -s st

# Live: Both strategies simultaneously
python src/main.py -s all

# === BACKTESTING ===

# Backtest: Long-Term only
python scripts/backtest_engine.py -s lt

# Backtest: Short-Term only
python scripts/backtest_engine.py -s st

# Backtest: Both strategies (separate summaries)
python scripts/backtest_engine.py -s all

# Backtest: with date range
python scripts/backtest_engine.py -s st --start 2026-01-01 --end 2026-03-28

# === FRONTEND ===

# Start the API server (required for frontend)
python src/api.py

# Start the frontend dashboard
cd frontend && npm run dev
```
