import pandas as pd
import numpy as np
from datetime import datetime
import os
import sys
import argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from main import analyze_market_state, get_decision
from trade_manager import (
    calculate_trade_levels, calculate_rr, check_circuit_breaker,
    load_paper_balance, save_paper_balance, update_paper_balance,
    PAPER_BALANCE_FILE_LT, PAPER_BALANCE_FILE_ST
)
from short_term_signals import generate_short_term_signal

# Paths to historical data
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
DATA_FILES = {
    "1m": os.path.join(DATA_DIR, "historical_1m.csv"),
    "5m": os.path.join(DATA_DIR, "historical_5m.csv"),
    "15m": os.path.join(DATA_DIR, "historical_15m.csv"),
    "1h": os.path.join(DATA_DIR, "historical_1h.csv"),
    "4h": os.path.join(DATA_DIR, "historical_4h.csv"),
    "1d": os.path.join(DATA_DIR, "historical_daily.csv")
}

LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
BACKTEST_LOG = os.path.join(LOGS_DIR, "backtest_log.csv")
BACKTEST_LOG_ST = os.path.join(LOGS_DIR, "backtest_log_short_term.csv")

def load_data(strategy="all"):
    """
    Load historical data for all timeframes.
    strategy: "all" (default), "lt" (long-term only), "st" (short-term only)

    For 1m/5m: Binance only retains ~1-2 months of minute-level data via its free API.
    To backtest short-term, we re-fetch the full available history (no start/end date
    restriction) so recent short-term backtests are possible. Old stale 1m/5m CSV files
    are replaced with fresh data.
    """
    dfs = {}
    short_term_tfs = ['1m', '5m']
    include_short_term = strategy in ("all", "st")

    # Load reference timeframes (15m/1h/4h/daily - these have years of history)
    ref_tfs = {k: v for k, v in DATA_FILES.items() if k not in short_term_tfs}
    for tf, path in ref_tfs.items():
        if not os.path.exists(path):
            print(f"[X] Missing {path}. Run fetch_historical_data.py first.")
            return None
        print(f"[LOAD] Loading {path}...")
        df = pd.read_csv(path)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        dfs[tf] = df

    # Fetch short-term timeframes (always re-fetch fresh - Binance only has ~recent data)
    for tf in short_term_tfs:
        if include_short_term:
            print(f"[FETCH] Fetching {tf} from Binance (paginating through full available history)...")
            try:
                import requests
                import sys
                # Fetch 1m/5m data from Binance using direct requests
                # Binance free API retains ~1-2 months of 1m/5m data
                # We fetch in chunks using startTime pagination going FORWARD from oldest available
                interval_ms = 60000 if tf == '1m' else 300000
                interval_label = '1m' if tf == '1m' else '5m'
                # Start from ~2 months ago (Binance's approximate limit)
                two_months_ago_ms = int((pd.Timestamp.now() - pd.Timedelta(days=60)).timestamp() * 1000)
                now_ms = int(pd.Timestamp.now().timestamp() * 1000)
                all_dfs = []
                batch_count = 0
                total_rows = 0
                current_start = two_months_ago_ms
                while True:
                    url = f"https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval={interval_label}&limit=1000&startTime={current_start}"
                    try:
                        resp = requests.get(url, timeout=30)
                        resp.raise_for_status()
                        data = resp.json()
                    except Exception as e:
                        print(f"   [X] API error: {e}", flush=True)
                        break
                    if not data:
                        break
                    df_batch = pd.DataFrame(data, columns=[
                        'timestamp', 'open', 'high', 'low', 'close', 'volume',
                        'close_time', 'qav', 'nat', 'tbb', 'tbq', 'ignore'
                    ])
                    df_batch['timestamp'] = pd.to_datetime(df_batch['timestamp'], unit='ms')
                    for col in ['open', 'high', 'low', 'close', 'volume']:
                        df_batch[col] = df_batch[col].astype(float)
                    df_batch = df_batch[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
                    all_dfs.append(df_batch)
                    batch_count += 1
                    total_rows += len(df_batch)
                    last_ts_ms = data[-1][0]
                    print(f"   [BATCH] Batch {batch_count}: {len(df_batch)} rows | total: {total_rows} | {df_batch['timestamp'].min()} -> {df_batch['timestamp'].max()}", flush=True)
                    if len(df_batch) < 1000 or last_ts_ms >= now_ms:
                        break
                    current_start = last_ts_ms + interval_ms
                    if batch_count >= 200:
                        print(f"   [WARN] Safety limit (200 batches). Stopping.", flush=True)
                        break
                if all_dfs:
                    df = pd.concat(all_dfs, ignore_index=True)
                    df = df.drop_duplicates(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
                    path = DATA_FILES[tf]
                    df.to_csv(path, index=False)
                    print(f"[SAVE] Saved {len(df)} {tf} candles ({batch_count} batches) to {path}")
                    print(f"   Date range: {df['timestamp'].min()} -> {df['timestamp'].max()}")
                    dfs[tf] = df
                else:
                    print(f"[WARN] Could not fetch {tf} data. Short-term strategy will be disabled.")
            except Exception as e:
                print(f"[WARN] Failed to fetch {tf} data: {e}. Short-term strategy will be disabled.")
        else:
            print(f"[WARN] {tf} data skipped (strategy=lt).")

    return dfs

def simulate_trade(df_15m, start_index, direction, entry_price, sl, tp1, tp2, mode="backtest"):
    """
    Simulates a trade outcome using subsequent 15m candles.
    In live mode: TP1 hit moves SL to breakeven, TP2 is checked only in subsequent candles (not same candle).
    In backtest mode: Same candle TP2 check is allowed (legacy behavior).
    Returns: (exit_price, exit_reason, pnl_pct, tp1_hit, tp2_hit, exit_time)
    """
    tp1_hit = False
    tp2_hit = False
    tp1_candle_idx = None  # candle index where TP1 was hit

    for i in range(start_index, len(df_15m)):
        candle = df_15m.iloc[i]
        high = candle['high']
        low = candle['low']
        current_time = candle['timestamp']

        # 1. Check SL
        if direction == "LONG":
            if low <= sl:
                return sl, "STOP_LOSS", -abs(sl - entry_price)/entry_price*100, tp1_hit, False, current_time

            if not tp1_hit and high >= tp1:
                tp1_hit = True
                tp1_candle_idx = i
                sl = entry_price  # Move to breakeven
                # In live mode: TP2 is checked only in SUBSEQUENT candles, not this one
                if mode == "live":
                    continue

            # TP2 check: only in same candle as TP1 in backtest mode; in live mode,
            # this only fires when tp1_candle_idx is set and we're at least one candle later
            if tp1_hit and tp2:
                if mode == "backtest":
                    # Same-candle TP2 check (legacy backtest behavior)
                    if high >= tp2:
                        return tp2, "TP2_HIT", abs(tp2 - entry_price)/entry_price*100, True, True, current_time
                else:
                    # Live mode: TP2 only checked on candles AFTER tp1_candle_idx
                    if tp1_candle_idx is not None and i > tp1_candle_idx and high >= tp2:
                        return tp2, "TP2_HIT", abs(tp2 - entry_price)/entry_price*100, True, True, current_time

        else:  # SHORT
            if high >= sl:
                return sl, "STOP_LOSS", -abs(sl - entry_price)/entry_price*100, tp1_hit, False, current_time

            if not tp1_hit and low <= tp1:
                tp1_hit = True
                tp1_candle_idx = i
                sl = entry_price  # Move to breakeven
                if mode == "live":
                    continue

            if tp1_hit and tp2:
                if mode == "backtest":
                    if low <= tp2:
                        return tp2, "TP2_HIT", abs(entry_price - tp2)/entry_price*100, True, True, current_time
                else:
                    if tp1_candle_idx is not None and i > tp1_candle_idx and low <= tp2:
                        return tp2, "TP2_HIT", abs(entry_price - tp2)/entry_price*100, True, True, current_time

    return df_15m.iloc[-1]['close'], "EXPIRED", 0, tp1_hit, False, df_15m.iloc[-1]['timestamp']


def simulate_short_term_trade(df_15m, start_index, direction, entry_price, sl, tp1, tp2, mode="backtest"):
    """
    Simulates a short-term scalping trade outcome using 15m candles.
    Short-term trades use tight SL/TP (0.2% SL, 0.3% TP1, 0.6% TP2).

    In live mode: TP2 timing on next candle only (wait for tp1_candle_idx + 1)
    In backtest mode: TP2 can trigger same candle as TP1

    Returns: (exit_price, exit_reason, pnl_pct, tp1_hit, tp2_hit, exit_time)
    """
    tp1_hit = False
    tp2_hit = False
    tp1_candle_idx = None

    for i in range(start_index, len(df_15m)):
        candle = df_15m.iloc[i]
        high = candle['high']
        low = candle['low']
        current_time = candle['timestamp']

        # 1. Check SL
        if direction == "LONG":
            if low <= sl:
                return sl, "STOP_LOSS", -abs(sl - entry_price) / entry_price * 100, tp1_hit, False, current_time

            if not tp1_hit and high >= tp1:
                tp1_hit = True
                tp1_candle_idx = i
                sl = entry_price * 0.999  # LONG: 0.1% buffer below entry
                # In live mode: TP2 is checked only on SUBSEQUENT candles
                if mode == "live":
                    continue

            # TP2 check
            if tp1_hit and tp2:
                if mode == "backtest":
                    # Same-candle TP2 check (legacy backtest behavior)
                    if high >= tp2:
                        return tp2, "TP2_HIT", abs(tp2 - entry_price) / entry_price * 100, True, True, current_time
                else:
                    # Live mode: TP2 only checked on candles AFTER tp1_candle_idx
                    if tp1_candle_idx is not None and i > tp1_candle_idx and high >= tp2:
                        return tp2, "TP2_HIT", abs(tp2 - entry_price) / entry_price * 100, True, True, current_time

        else:  # SHORT
            if high >= sl:
                return sl, "STOP_LOSS", -abs(sl - entry_price) / entry_price * 100, tp1_hit, False, current_time

            if not tp1_hit and low <= tp1:
                tp1_hit = True
                tp1_candle_idx = i
                sl = entry_price * 1.001  # SHORT: 0.1% buffer above entry
                if mode == "live":
                    continue

            if tp1_hit and tp2:
                if mode == "backtest":
                    if low <= tp2:
                        return tp2, "TP2_HIT", abs(entry_price - tp2) / entry_price * 100, True, True, current_time
                else:
                    if tp1_candle_idx is not None and i > tp1_candle_idx and low <= tp2:
                        return tp2, "TP2_HIT", abs(entry_price - tp2) / entry_price * 100, True, True, current_time

    return df_15m.iloc[-1]['close'], "EXPIRED", 0, tp1_hit, False, df_15m.iloc[-1]['timestamp']

def run_backtest(start_date=None, end_date=None, mode="live", strategy="all"):
    """
    Run backtest with optional mode and strategy flags.

    strategy: "all" (default), "lt" (long-term only), "st" (short-term only)

    mode="live":     Replicates live trading behavior:
                     - SIGNAL_PENDING state between score >= 5 and trade entry
                     - Stale signal check on next candle (1% price move or direction change)
                     - TP1 hit moves SL to breakeven; TP2 checked only on subsequent candles

    mode="backtest": Legacy behavior (no stale checking, same-candle TP2 allowed)
    """
    dfs = load_data(strategy=strategy)
    if not dfs: return

    df_15m = dfs['15m']
    if start_date:
        df_15m = df_15m[df_15m['timestamp'] >= start_date]
    if end_date:
        df_15m = df_15m[df_15m['timestamp'] <= end_date]

    # Check if short-term data (1m/5m) is available
    run_lt = strategy in ("all", "lt")
    run_st = strategy in ("all", "st") and '1m' in dfs and '5m' in dfs and len(dfs['1m']) > 100 and len(dfs['5m']) > 100
    if run_st:
        print(f"[STAT] Short-term data available: {len(dfs['1m'])} 1m candles, {len(dfs['5m'])} 5m candles")
        # Trim 15m to the 1m/5m date range so we only backtest where data actually exists
        st_start = dfs['1m']['timestamp'].min()
        st_end = dfs['1m']['timestamp'].max()
        df_15m_st = df_15m[(df_15m['timestamp'] >= st_start) & (df_15m['timestamp'] <= st_end)]
        print(f"[STAT] ST backtest window: {st_start} -> {st_end} ({len(df_15m_st)} 15m candles)")
        if len(df_15m_st) == 0:
            print("[WARN] No 15m candles overlap with 1m/5m range. Short-term backtest skipped.")
            run_st = False
        else:
            df_15m = df_15m_st
    elif strategy == "st":
        print("[WARN] Short-term data (1m/5m) not available. Cannot run short-term strategy.")

    strategy_label = {"all": "both", "lt": "long-term", "st": "short-term"}[strategy]
    print(f"\n[START] Starting Backtest on {len(df_15m)} 15M candles... (mode={mode}, strategy={strategy_label})")

    results = []
    results_st = []  # Short-term trades
    active_trade_until = None
    active_trade_until_st = None  # Short-term active trade

    # --- [SAFE] BACKTEST CIRCUIT BREAKER STATE ---
    bt_state = {
        "peak_equity": 0,
        "current_equity": 0,
        "circuit_breaker_until": 0  # Float timestamp to match trade_manager
    }

    # --- [STAT] PAPER TRADING BALANCE STATE (separated by strategy) ---
    # LT and ST each start fresh at $100 - no cross-contamination
    paper_balance_state_lt = {"balance": 100.0, "trades": [], "peak_balance": 100.0}
    paper_balance_state_st = {"balance": 100.0, "trades": [], "peak_balance": 100.0}
    save_paper_balance(paper_balance_state_lt, PAPER_BALANCE_FILE_LT)  # Initialize LT file
    save_paper_balance(paper_balance_state_st, PAPER_BALANCE_FILE_ST)  # Initialize ST file

    # Pending trade state for live-mode stale signal checking
    pending_trade = None  # {'entry_price', 'entry_idx', 'direction', 'sl', 'tp1', 'tp2', 'score', 'signal_candle_close'}
    pending_trade_st = None  # Short-term pending trade

    # We need at least 500 candles for the higher timeframes to have S/R levels
    # So we start our loop after the first 500 15M candles have passed
    # and we have enough data in 4H/Daily too.
    start_idx = 500  # Safe buffer

    try:
        total_candles = len(df_15m) - start_idx
        last_progress_pct = 0
        candles_processed = 0
        print(f"  [START] Processing {total_candles:,} candles... (first output in ~5 seconds)")
        for i in range(start_idx, len(df_15m)):
            candles_processed += 1
            # Progress indicator every 5% OR every 500 candles
            pct = int((i - start_idx) / total_candles * 100)
            if pct >= last_progress_pct + 5 or candles_processed % 500 == 0:
                print(f"  [WAIT] Progress: {pct}% ({i - start_idx:,}/{total_candles:,} candles)")
                last_progress_pct = pct

            current_15m = df_15m.iloc[i]
            now = current_15m['timestamp']
            current_price = current_15m['close']

            # Skip if we are currently in a simulated trade
            if active_trade_until and now <= active_trade_until:
                continue

            sync_dfs = {}
            for tf in ["1h", "4h", "1d"]:
                sync_dfs[tf] = dfs[tf][dfs[tf]['timestamp'] < now].tail(500)

            if any(len(v) < 200 for v in sync_dfs.values()):
                continue

            # --- LONG-TERM ANALYSIS (only when running LT strategy) ---
            score, reasons, base_score, market_structure, signals, tf_data, rsi_4h, macd_status_4h, macd_status_1h = \
                (None,) * 9
            if run_lt:
                score, reasons, base_score, market_structure, signals, tf_data, rsi_4h, macd_status_4h, macd_status_1h = \
                    analyze_market_state(sync_dfs['4h'], sync_dfs['1h'], df_15m.iloc[:i+1].tail(500), sync_dfs['1d'])

            # [SAFE] CIRCUIT BREAKER CHECK
            is_blocked = False
            if run_lt:
                is_blocked, _ = check_circuit_breaker(bt_state, sum(r['pnl_pct'] for r in results), now_ts=now.timestamp(), skip_save=True)

            # --- LIVE MODE: Handle LONG-TERM SIGNAL_PENDING stale check and trade entry ---
            if run_lt and mode == "live" and pending_trade is not None:
                # Check stale: 1% price move OR direction change
                price_move_pct = abs(current_price - pending_trade['entry_price']) / pending_trade['entry_price'] * 100
                is_stale = price_move_pct > 1.0
                direction_changed = (pending_trade['direction'] == "LONG" and score < 0) or \
                                    (pending_trade['direction'] == "SHORT" and score > 0)

                if is_stale or direction_changed:
                    stale_reason = "1% move" if is_stale else "direction_changed"
                    pending_trade = None

                if pending_trade is not None:
                    # Enter trade from the candle AFTER the stale check
                    direction = pending_trade['direction']
                    sl = pending_trade['sl']
                    tp1 = pending_trade['tp1']
                    tp2 = pending_trade['tp2']
                    entry_idx = i  # entry is on the confirming candle

                    exit_price, exit_reason, pnl_pct, tp1_hit, tp2_hit, exit_time = \
                        simulate_trade(df_15m, entry_idx + 1, direction, current_price, sl, tp1, tp2, mode="live")

                    duration = (exit_time - now).total_seconds() / 60
                    risk = abs(current_price - sl)
                    reward = abs(exit_price - current_price)
                    rr_achieved = round(reward / risk, 2) if risk > 0 else 0

                    trade_result = {
                        "timestamp_entry": now,
                        "timestamp_exit": exit_time,
                        "direction": direction,
                        "entry_price": current_price,
                        "sl_price": sl,
                        "tp1_price": tp1,
                        "tp2_price": tp2,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "pnl_pct": pnl_pct,
                        "rr_achieved": rr_achieved,
                        "confluence_score": pending_trade['score'],
                        "signal_reasons": pending_trade['reasons'],
                        "tp1_hit": tp1_hit,
                        "tp2_hit": tp2_hit,
                        "sl_hit": exit_reason == "STOP_LOSS",
                        "duration_minutes": duration
                    }
                    paper_balance_state_lt['balance'] = update_paper_balance(trade_result, PAPER_BALANCE_FILE_LT)
                    paper_balance_state_lt['peak_balance'] = max(paper_balance_state_lt['peak_balance'], paper_balance_state_lt['balance'])
                    trade_result['cumulative_balance_after'] = paper_balance_state_lt['balance']
                    results.append(trade_result)
                    active_trade_until = exit_time
                    pending_trade = None
                    print(f"  [TRADE] Trade: {now} | {direction} | {exit_reason} | {pnl_pct:+.2f}% | Balance: ${paper_balance_state_lt['balance']:.2f}")
                    continue  # move to next candle

            # --- LIVE MODE: Handle SHORT-TERM SIGNAL_PENDING stale check and trade entry ---
            if run_st and mode == "live" and pending_trade_st is not None:
                # Check stale: 1% price move
                price_move_pct = abs(current_price - pending_trade_st['entry_price']) / pending_trade_st['entry_price'] * 100
                is_stale = price_move_pct > 1.0

                if is_stale:
                    pending_trade_st = None
                else:
                    # Enter short-term trade
                    direction = pending_trade_st['direction']
                    sl = pending_trade_st['sl']
                    tp1 = pending_trade_st['tp1']
                    tp2 = pending_trade_st['tp2']
                    entry_idx = i

                    exit_price, exit_reason, pnl_pct, tp1_hit, tp2_hit, exit_time = \
                        simulate_short_term_trade(df_15m, entry_idx + 1, direction, current_price, sl, tp1, tp2, mode="live")

                    duration = (exit_time - now).total_seconds() / 60
                    risk = abs(current_price - sl)
                    reward = abs(exit_price - current_price)
                    rr_achieved = round(reward / risk, 2) if risk > 0 else 0

                    trade_result = {
                        "timestamp_entry": now,
                        "timestamp_exit": exit_time,
                        "direction": direction,
                        "entry_price": current_price,
                        "sl_price": sl,
                        "tp1_price": tp1,
                        "tp2_price": tp2,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "pnl_pct": pnl_pct,
                        "rr_achieved": rr_achieved,
                        "confluence_score": pending_trade_st['score'],
                        "signal_reasons": "|".join(pending_trade_st['reasons']) if isinstance(pending_trade_st['reasons'], list) else pending_trade_st['reasons'],
                        "tp1_hit": tp1_hit,
                        "tp2_hit": tp2_hit,
                        "sl_hit": exit_reason == "STOP_LOSS",
                        "duration_minutes": duration
                    }
                    paper_balance_state_st['balance'] = update_paper_balance(trade_result, PAPER_BALANCE_FILE_ST)
                    paper_balance_state_st['peak_balance'] = max(paper_balance_state_st['peak_balance'], paper_balance_state_st['balance'])
                    trade_result['cumulative_balance_after'] = paper_balance_state_st['balance']
                    results_st.append(trade_result)
                    active_trade_until_st = exit_time
                    pending_trade_st = None
                    print(f"  [TARGET] Short-term: {now} | {direction} | {exit_reason} | {pnl_pct:+.2f}% | Balance: ${paper_balance_state_st['balance']:.2f}")
                    continue

            # Skip if in short-term active trade
            if active_trade_until_st and now <= active_trade_until_st:
                continue

            # --- LONG-TERM: New signal detection (both modes) ---
            if run_lt and abs(score) >= 5:
                # In backtest mode, circuit breaker BLOCKS trades (hard block)
                # In live mode, circuit breaker is ADVISORY only (matches live behavior)
                if is_blocked and mode == "backtest":
                    continue

                direction = "LONG" if score > 0 else "SHORT"

                sl, tp1, tp2 = calculate_trade_levels(direction, current_price, market_structure)
                if not sl or not tp1:
                    continue

                if mode == "backtest":
                    # Legacy: enter trade immediately (no stale checking)
                    exit_price, exit_reason, pnl_pct, tp1_hit, tp2_hit, exit_time = \
                        simulate_trade(df_15m, i + 1, direction, current_price, sl, tp1, tp2, mode="backtest")

                    duration = (exit_time - now).total_seconds() / 60
                    risk = abs(current_price - sl)
                    reward = abs(exit_price - current_price)
                    rr_achieved = round(reward / risk, 2) if risk > 0 else 0

                    trade_result = {
                        "timestamp_entry": now,
                        "timestamp_exit": exit_time,
                        "direction": direction,
                        "entry_price": current_price,
                        "sl_price": sl,
                        "tp1_price": tp1,
                        "tp2_price": tp2,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "pnl_pct": pnl_pct,
                        "rr_achieved": rr_achieved,
                        "confluence_score": score,
                        "signal_reasons": "|".join(reasons),
                        "tp1_hit": tp1_hit,
                        "tp2_hit": tp2_hit,
                        "sl_hit": exit_reason == "STOP_LOSS",
                        "duration_minutes": duration
                    }
                    paper_balance_state_lt['balance'] = update_paper_balance(trade_result, PAPER_BALANCE_FILE_LT)
                    paper_balance_state_lt['peak_balance'] = max(paper_balance_state_lt['peak_balance'], paper_balance_state_lt['balance'])
                    trade_result['cumulative_balance_after'] = paper_balance_state_lt['balance']
                    results.append(trade_result)
                    active_trade_until = exit_time
                    print(f"  [TRADE] Trade: {now} | {direction} | {exit_reason} | {pnl_pct:+.2f}% | Balance: ${paper_balance_state_lt['balance']:.2f}")
                else:
                    # mode == "live": enter SIGNAL_PENDING; stale check happens on next candle
                    pending_trade = {
                        'entry_price': current_price,
                        'entry_idx': i,
                        'direction': direction,
                        'sl': sl,
                        'tp1': tp1,
                        'tp2': tp2,
                        'score': score,
                        'reasons': "|".join(reasons)
                    }

            # --- SHORT-TERM SIGNAL GENERATION ---
            if run_st:
                # Sync 1m and 5m data to current time
                if '1m' in dfs and '5m' in dfs:
                    df_1m_sync = dfs['1m'][dfs['1m']['timestamp'] < now].tail(200)
                    df_5m_sync = dfs['5m'][dfs['5m']['timestamp'] < now].tail(200)
                    df_15m_sync = df_15m.iloc[:i+1].tail(200)

                    # Check we have enough data
                    if len(df_1m_sync) >= 50 and len(df_5m_sync) >= 50 and len(df_15m_sync) >= 50:
                        st_signal = generate_short_term_signal(df_1m_sync.copy(), df_5m_sync.copy(), df_15m_sync.copy())

                        if st_signal:
                            direction = st_signal['direction']
                            sl = st_signal['stop_loss']
                            tp1 = st_signal['tp1']
                            tp2 = st_signal['tp2']
                            score_st = st_signal['confluence_score']
                            reasons_st = st_signal['signal_reasons']

                            if mode == "backtest":
                                # Execute immediately in backtest mode
                                exit_price, exit_reason, pnl_pct, tp1_hit, tp2_hit, exit_time = \
                                    simulate_short_term_trade(df_15m, i + 1, direction, current_price, sl, tp1, tp2, mode="backtest")

                                duration = (exit_time - now).total_seconds() / 60
                                risk = abs(current_price - sl)
                                reward = abs(exit_price - current_price)
                                rr_achieved = round(reward / risk, 2) if risk > 0 else 0

                                trade_result = {
                                    "timestamp_entry": now,
                                    "timestamp_exit": exit_time,
                                    "direction": direction,
                                    "entry_price": current_price,
                                    "sl_price": sl,
                                    "tp1_price": tp1,
                                    "tp2_price": tp2,
                                    "exit_price": exit_price,
                                    "exit_reason": exit_reason,
                                    "pnl_pct": pnl_pct,
                                    "rr_achieved": rr_achieved,
                                    "confluence_score": score_st,
                                    "signal_reasons": "|".join(reasons_st) if isinstance(reasons_st, list) else str(reasons_st),
                                    "tp1_hit": tp1_hit,
                                    "tp2_hit": tp2_hit,
                                    "sl_hit": exit_reason == "STOP_LOSS",
                                    "duration_minutes": duration
                                }
                                paper_balance_state_st['balance'] = update_paper_balance(trade_result, PAPER_BALANCE_FILE_ST)
                                paper_balance_state_st['peak_balance'] = max(paper_balance_state_st['peak_balance'], paper_balance_state_st['balance'])
                                trade_result['cumulative_balance_after'] = paper_balance_state_st['balance']
                                results_st.append(trade_result)
                                active_trade_until_st = exit_time
                                print(f"  [TARGET] Short-term: {now} | {direction} | {exit_reason} | {pnl_pct:+.2f}% | Balance: ${paper_balance_state_st['balance']:.2f}")
                            else:
                                # mode == "live": enter SIGNAL_PENDING for short-term; stale check happens on next candle
                                pending_trade_st = {
                                    'entry_price': current_price,
                                    'entry_idx': i,
                                    'direction': direction,
                                    'sl': sl,
                                    'tp1': tp1,
                                    'tp2': tp2,
                                    'score': score_st,
                                    'reasons': reasons_st
                                }

    except KeyboardInterrupt:
        print("\n[STOP] Backtest stopped by user. Saving partial results...")

    # --- SAVE LONG-TERM RESULTS ---
    if results:
        results_df = pd.DataFrame(results)
        results_df.to_csv(BACKTEST_LOG, index=False)
        print(f"\n[OK] Backtest Complete! {len(results)} long-term trades logged to {BACKTEST_LOG}")
    else:
        print("\n[WARN] No long-term trades executed.")

    # --- SAVE SHORT-TERM RESULTS ---
    if results_st:
        results_st_df = pd.DataFrame(results_st)
        results_st_df.to_csv(BACKTEST_LOG_ST, index=False)
        print(f"[OK] Short-term backtest complete! {len(results_st)} short-term trades logged to {BACKTEST_LOG_ST}")
    else:
        print("[WARN] No short-term trades executed.")

    # --- PAPER TRADING SUMMARY (separated by strategy) ---
    # Load final balances from their respective files
    final_paper_state_lt = load_paper_balance(PAPER_BALANCE_FILE_LT) if run_lt else None
    final_paper_state_st = load_paper_balance(PAPER_BALANCE_FILE_ST) if run_st else None

    print(f"\n[STAT] PAPER TRADING SUMMARY:")
    if run_lt:
        print(f"\n  LONG-TERM:")
        print(f"   Final Balance:    ${final_paper_state_lt['balance']:.2f}")
        print(f"   Peak Balance:     ${final_paper_state_lt['peak_balance']:.2f}")
        print(f"   Net P&L:           ${final_paper_state_lt['balance'] - 100.0:.2f} ({(final_paper_state_lt['balance'] - 100.0) / 100.0 * 100:.2f}%)")
        print(f"   Total Trades:      {len(results)}")
        print(f"   Paper balance saved to {PAPER_BALANCE_FILE_LT}")
    if run_st:
        print(f"\n  SHORT-TERM:")
        print(f"   Final Balance:    ${final_paper_state_st['balance']:.2f}")
        print(f"   Peak Balance:     ${final_paper_state_st['peak_balance']:.2f}")
        print(f"   Net P&L:           ${final_paper_state_st['balance'] - 100.0:.2f} ({(final_paper_state_st['balance'] - 100.0) / 100.0 * 100:.2f}%)")
        print(f"   Total Trades:      {len(results_st)}")
        print(f"   Paper balance saved to {PAPER_BALANCE_FILE_ST}")

    # --- SHORT-TERM BREAKDOWN (if any trades) ---
    if results_st:
        wins_st = [t for t in results_st if t['pnl_pct'] > 0]
        tp2_hits_st = [t for t in results_st if t['tp2_hit']]
        print(f"\n  SHORT-TERM BREAKDOWN:")
        print(f"   Win Rate:     {len(wins_st)}/{len(results_st)} ({len(wins_st)/len(results_st)*100:.1f}%)")
        print(f"   TP2 Hit Rate: {len(tp2_hits_st)}/{len(results_st)} ({len(tp2_hits_st)/len(results_st)*100:.1f}%)")
        print(f"   Avg Duration: {sum(t['duration_minutes'] for t in results_st)/len(results_st):.1f} min")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backtest the trading bot strategies.")
    parser.add_argument("--strategy", "-s", choices=["lt", "st", "all"], default="all",
                        help="Strategy to backtest: 'lt' (long-term), 'st' (short-term), 'all' (both, default)")
    parser.add_argument("--mode", "-m", choices=["live", "backtest"], default="live",
                        help="'live' replicates real-time behavior; 'backtest' is legacy (default: live)")
    parser.add_argument("--start", help="Start date (YYYY-MM-DD). Default: use all available data")
    parser.add_argument("--end", help="End date (YYYY-MM-DD). Default: use all available data")
    args = parser.parse_args()

    run_backtest(
        start_date=args.start,
        end_date=args.end,
        mode=args.mode,
        strategy=args.strategy
    )
