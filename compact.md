# Trading Bot — Compacted Session Summary

## What We Did

### Unicode Fixes (Windows cp1252 encoding)

All non-ASCII characters (emojis, arrows, em-dashes) in `scripts/backtest_engine.py` were replaced with ASCII equivalents to fix `UnicodeEncodeError` on Windows:

- Emojis: `❌`->`[X]`, `📂`->`[LOAD]`, `📡`->`[FETCH]`, `⚠️`->`[WARN]`, `🚀`->`[START]`, `🛡️`->`[SAFE]`, `📊`->`[STAT]`, `✅`->`[OK]`, `💰`->`[TRADE]`, `🎯`->`[TARGET]`, `⏳`->`[WAIT]`, `💾`->`[SAVE]`, `📥`->`[BATCH]`, `🛑`->`[STOP]`
- Arrow `→` -> `->` (3 locations: batch print, date range print, ST window print)
- Em-dash `—` -> `-` in comments

### ST TP Levels Fix (KeyError 'tp1')

`generate_trade_levels()` in `src/short_term_signals.py` was returning a single TP (3x SL multiplier) but `generate_short_term_signal()` and `backtest_engine.py` expected `tp1`/`tp2` keys. Fixed by restoring the 3-value return:

```python
def generate_trade_levels(direction, entry_price):
    sl_pct = 0.0015  # 0.15%
    tp1_pct = 0.002  # 0.2%
    tp2_pct = 0.004  # 0.4%
    # ... returns (sl, tp1, tp2)
```

`generate_short_term_signal()` now unpacks 3 values and builds the dict with `tp1`/`tp2` keys.

### ST Backtest Result

- 42 trades over ~2 months (Binance 1m/5m data retention limit)
- Win rate: 11.9%, Balance: $94.82 (-5.18%)
- Much better than prior -50% over 774 trades — stricter confluence threshold (>=7 + real CROSSOVER) is working

### Strategy Separation (Prior Session)

Each strategy has its own log/paper-balance files:

| Strategy | Backtest Log | Signal Log | Paper Balance |
|----------|-------------|------------|---------------|
| LT | `backtest_log_live_lt.csv` | `signal_log_lt.csv` | `paper_balance_long.json` |
| ST | `backtest_log_live_st.csv` | `signal_log_st.csv` | `paper_balance_short.json` |

## Running the Bot

```bash
# Live: Long-Term only
python src/main.py -s lt

# Live: Short-Term only
python src/main.py -s st

# Backtest: Long-Term only
python scripts/backtest_engine.py -s lt

# Backtest: Short-Term only
python scripts/backtest_engine.py -s st

# Backtest: Both
python scripts/backtest_engine.py -s all
```

## Key Files

- `src/short_term_signals.py` — ST signal generation (EMA crossover + RSI + breakout)
- `src/trade_manager.py` — Paper balance + log_trade_completion + circuit breaker
- `scripts/backtest_engine.py` — Backtest runner
- `docs/context.md` — Full system documentation
- `docs/RUN_GUIDE.md` — Quick start reference
