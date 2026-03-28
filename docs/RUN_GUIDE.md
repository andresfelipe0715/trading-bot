# Trading Bot Quick Start Guide

## Live Trading (3 terminals)

### Terminal 1 — Backend (Trading Logic)
```bash
# Long-Term strategy
python src/main.py -s lt

# Short-Term strategy
python src/main.py -s st

# Both strategies
python src/main.py -s all
```

### Terminal 2 — API Gateway
```bash
python src/api.py
```

### Terminal 3 — Frontend (Dashboard)
```bash
cd frontend
npm run dev
```

---

## Backtesting

```bash
# Long-Term only
python scripts/backtest_engine.py -s lt

# Short-Term only
python scripts/backtest_engine.py -s st

# Both strategies (separate summaries)
python scripts/backtest_engine.py -s all

# With date range
python scripts/backtest_engine.py -s st --start 2026-01-01 --end 2026-03-28

# Legacy mode (same-candle TP2 allowed)
python scripts/backtest_engine.py -s st -m backtest
```

Strategy flag `-s` options: `lt` | `st` | `all` (default: `all`)
Mode flag `-m` options: `live` (default, recommended) | `backtest`

---

## Reset Logs / Paper Balance

```bash
# Reset all logs and paper balance
rm logs/backtest_log*.csv
rm logs/backtest_log_live*.csv
rm logs/signal_log*.csv
rm logs/paper_balance*.json
rm logs/paper_balance_backtest.json

# Reset only short-term backtest data
rm logs/backtest_log_short_term.csv
rm logs/paper_balance_short.json
```

---

## First Time Setup

**Backend:**
```bash
pip install -r requirements.txt
```

**Frontend:**
```bash
cd frontend
npm install
```

---

## Paper Trading Notes

Each strategy maintains its own paper balance starting at **$100**:

| Strategy | Balance File |
|----------|-------------|
| Long-Term | `logs/paper_balance_long.json` |
| Short-Term | `logs/paper_balance_short.json` |

When running `-s all` in backtest, each strategy starts fresh at $100 independently.
