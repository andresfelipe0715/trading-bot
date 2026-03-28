import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import time
import json
import pandas as pd
import argparse
from datetime import datetime
from data import fetch_binance_ohlcv
from indicators import calculate_indicators
from macd_divergence import detect_macd_divergence
from rsi_divergence import detect_rsi_divergence
from confluence import calculate_confluence, get_decision
from market_structure import get_sr_levels, get_sma200_status
from gemini import analyze_signals
#from ollama_ai import analyze_signals_ollama as analyze_signals
from trade_manager import (
    calculate_trade_levels, calculate_rr, save_active_trade,
    load_active_trade, clear_active_trade, log_signal, log_trade_completion,
    save_bot_state, load_bot_state, update_signal_log, check_circuit_breaker,
    BACKTEST_LOG_LIVE, BACKTEST_LOG_LIVE_LT, BACKTEST_LOG_LIVE_ST,
    load_paper_balance, update_paper_balance, LOGS_DIR
)
from short_term_signals import generate_short_term_signal
import shutil

# === Short-term paper balance file ===
PAPER_BALANCE_FILE_ST = os.path.join(LOGS_DIR, "paper_balance_short.json")
ACTIVE_TRADE_FILE_ST = os.path.join(LOGS_DIR, "active_trade_short.json")


def load_paper_balance_st():
    """Load paper balance for short-term trades."""
    if not os.path.exists(PAPER_BALANCE_FILE_ST):
        return {"balance": 100.0, "trades": [], "peak_balance": 100.0}
    try:
        with open(PAPER_BALANCE_FILE_ST, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {"balance": 100.0, "trades": [], "peak_balance": 100.0}


def save_paper_balance_st(state):
    """Save short-term paper balance atomically."""
    temp_file = PAPER_BALANCE_FILE_ST + ".tmp"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=2)
    shutil.move(temp_file, PAPER_BALANCE_FILE_ST)


def update_paper_balance_st(trade_result):
    """Apply P&L from a short-term trade to the paper balance."""
    state = load_paper_balance_st()

    pnl_pct = trade_result.get('pnl_pct', 0)
    pnl_dollars = state['balance'] * (pnl_pct / 100)

    state['balance'] += pnl_dollars

    if state['balance'] > state['peak_balance']:
        state['peak_balance'] = state['balance']

    ts_exit = trade_result.get('timestamp_exit')
    if ts_exit is not None:
        ts_exit = str(ts_exit)
    else:
        ts_exit = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    trade_record = {
        'timestamp': ts_exit,
        'direction': trade_result.get('direction'),
        'entry_price': trade_result.get('entry_price'),
        'exit_price': trade_result.get('exit_price'),
        'pnl_pct': pnl_pct,
        'pnl_dollars': pnl_dollars,
        'balance_after': state['balance'],
        'exit_reason': trade_result.get('exit_reason'),
        'duration_minutes': trade_result.get('duration_minutes')
    }
    state['trades'].append(trade_record)

    save_paper_balance_st(state)
    return state['balance']


def save_active_trade_st(trade_data):
    """Saves short-term active trade atomically."""
    temp_file = ACTIVE_TRADE_FILE_ST + ".tmp"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(trade_data, f, indent=2)
    shutil.move(temp_file, ACTIVE_TRADE_FILE_ST)


def load_active_trade_st():
    """Loads short-term active trade."""
    if not os.path.exists(ACTIVE_TRADE_FILE_ST):
        return None
    try:
        with open(ACTIVE_TRADE_FILE_ST, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return None


def clear_active_trade_st():
    """Clears short-term active trade."""
    if os.path.exists(ACTIVE_TRADE_FILE_ST):
        os.remove(ACTIVE_TRADE_FILE_ST)

def get_macd_status(df):
    hist = df['macd_hist'].values
    macd_line = df['macd'].values
    if len(hist) < 4: return "neutral"
    
    h_now = hist[-1]
    h_prev = hist[-2]
    h_prev2 = hist[-3]
    m_now = macd_line[-1]
    
    # 1. CHECK FOR ACTUAL CROSS
    if h_now > 0 and h_prev <= 0:
        return "Strong Bullish Cross" if m_now < 0 else "Exhaustive Bullish Cross"
    if h_now < 0 and h_prev >= 0:
        return "Strong Bearish Cross" if m_now > 0 else "Exhaustive Bearish Cross"
    
    # 2. CHECK FOR IMMINENT CROSS (Strict Math)
    # Moving towards zero
    if h_now < 0: # Looking for cross UP
        shrinkage_now = h_now - h_prev
        shrinkage_prev = h_prev - h_prev2
        if shrinkage_now > 0: # Actively shrinking towards zero
            is_tight = abs(h_now) < abs(shrinkage_now) * 1.5
            is_accelerating = shrinkage_now > shrinkage_prev
            if is_tight and is_accelerating:
                return "Imminent Bullish Cross"
    elif h_now > 0: # Looking for cross DOWN
        shrinkage_now = h_now - h_prev
        shrinkage_prev = h_prev - h_prev2
        if shrinkage_now < 0: # Actively shrinking towards zero
            is_tight = abs(h_now) < abs(shrinkage_now) * 1.5
            is_accelerating = abs(shrinkage_now) > abs(shrinkage_prev)
            if is_tight and is_accelerating:
                return "Imminent Bearish Cross"

    # 3. NORMAL MOMENTUM
    if h_now > 0:
        return "Bullish Momentum Growing" if h_now > h_prev else "Bullish Momentum Fading"
    else:
        return "Bearish Momentum Growing" if h_now < h_prev else "Bearish Momentum Fading"

from signal_processor import filter_signals

def parse_ai_response(text):
    """
    Extracts DECISION, ENTRY CONDITION, and INVALIDATION from Gemini's response for memory.
    """
    entry = "None"
    invalidation = "None"
    decision = "WAIT"
    
    # Simple line-based parsing
    for line in text.split('\n'):
        clean_line = line.strip().replace("**", "") # Remove markdown bold
        if clean_line.startswith("ENTRY CONDITION:"):
            entry = clean_line.split(":", 1)[1].strip()
        elif clean_line.startswith("INVALIDATION:"):
            invalidation = clean_line.split(":", 1)[1].strip()
        elif clean_line.startswith("DECISION:"):
            decision = clean_line.split(":", 1)[1].strip()
            
    return decision, entry, invalidation

def clean_for_json(obj):
    """
    Recursively converts NumPy types to standard Python types for JSON serialization.
    """
    import numpy as np
    if isinstance(obj, dict):
        return {k: clean_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_for_json(i) for i in obj]
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (int, float, str, bool)) or obj is None:
        return obj
    else:
        return str(obj)

def save_state(data):
    """
    Saves the current bot state to a JSON file for the frontend.
    """
    try:
        clean_data = clean_for_json(data)
        logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
        state_path = os.path.join(logs_dir, "state.json")
        with open(state_path, "w", encoding='utf-8') as f:
            json.dump(clean_data, f, indent=4)
    except Exception as e:
        print(f"  ⚠️ Error saving state: {e}")

def analyze_market_state(df_4h, df_1h, df_15m, df_daily, symbol="BTCUSDT"):
    """
    Core analysis logic decoupled from the main loop for backtest parity.
    Returns: (score, reasons, base_score, market_structure, signals, tf_data, rsi_4h, macd_status_4h, macd_status_1h)
    """
    # 📍 DETECTING MARKET STRUCTURE
    levels_4h = get_sr_levels(df_4h, "4H")
    levels_daily = get_sr_levels(df_daily, "Daily")
    sma200_data = get_sma200_status(df_4h)
    
    market_structure = clean_for_json({
        '4h_levels': levels_4h,
        'daily_levels': levels_daily,
        'sma200': sma200_data
    })
    
    # 📊 CALCULATE INDICATORS (Assumes df already has indicators or we calculate them here)
    # To be safe and deterministic, we re-calculate here
    df_4h_ind = calculate_indicators(df_4h)
    df_1h_ind = calculate_indicators(df_1h)
    df_15m_ind = calculate_indicators(df_15m)
    
    # 🔍 DETECT RAW SIGNALS
    raw_signals_4h = detect_macd_divergence(df_4h_ind) + detect_rsi_divergence(df_4h_ind)
    raw_signals_1h = detect_macd_divergence(df_1h_ind) + detect_rsi_divergence(df_1h_ind)
    raw_signals_15m = detect_macd_divergence(df_15m_ind) + detect_rsi_divergence(df_15m_ind)
    
    # 🧹 FILTER & SCALE
    signals_4h, _ = filter_signals(raw_signals_4h, len(df_4h_ind)-1, "4H")
    signals_1h, _ = filter_signals(raw_signals_1h, len(df_1h_ind)-1, "1H")
    signals_15m, _ = filter_signals(raw_signals_15m, len(df_15m_ind)-1, "15M")

    macd_status_4h = get_macd_status(df_4h_ind)
    macd_status_1h = get_macd_status(df_1h_ind)
    rsi_4h = df_4h_ind['rsi'].iloc[-1]
    
    # --- 📈 TREND FILTER (10-Candle Histogram Consistency) ---
    hist_4h = df_4h_ind['macd_hist'].tail(10).values
    all_positive = all(h > 0 for h in hist_4h) and len(hist_4h) >= 10
    all_negative = all(h < 0 for h in hist_4h) and len(hist_4h) >= 10
    
    trend_blocked_shorts = all_positive # Trend too strong UP, don't short
    trend_blocked_longs = all_negative  # Trend too strong DOWN, don't long

    tf_data = {
        '4h': {'rsi': rsi_4h, 'macd_status': macd_status_4h, 'signals': signals_4h},
        '1h': {'rsi': df_1h_ind['rsi'].iloc[-1], 'macd_status': macd_status_1h, 'signals': signals_1h},
        '15m': {'rsi': df_15m_ind['rsi'].iloc[-1], 'signals': signals_15m},
        'market_structure': market_structure,
        'trend_filters': {'blocked_shorts': trend_blocked_shorts, 'blocked_longs': trend_blocked_longs}
    }
    
    score, reasons, base_score = calculate_confluence(tf_data)
    
    # Optional: Add reason to signal log if trend blocked
    if score < 0 and trend_blocked_shorts:
        reasons.append("SHORT BLOCKED (4H Trend too strong UP)")
        score = 0
    if score > 0 and trend_blocked_longs:
        reasons.append("LONG BLOCKED (4H Trend too strong DOWN)")
        score = 0

    all_signals = {'4h': signals_4h, '1h': signals_1h, '15m': signals_15m}
    
    return score, reasons, base_score, market_structure, all_signals, tf_data, rsi_4h, macd_status_4h, macd_status_1h

def run_bot(strategy="all"):
    print("🚀 Starting Multi-Timeframe Trading Bot with Memory...")

    run_lt = strategy in ("all", "lt")
    run_st = strategy in ("all", "st")
    print(f"📋 Strategy: {'both' if strategy == 'all' else strategy.upper()} (LT={run_lt}, ST={run_st})")

    # Configuration
    symbol = "BTCUSDT"
    backtest_mode = False

    # Short-term cycle tracking
    st_cycle_count = 0  # Counts 1-minute cycles; long-term runs every 15

    while True:
        try:
            now_dt = datetime.now()
            now = now_dt.strftime("%Y-%m-%d %H:%M:%S")
            from datetime import timedelta
            next_refresh = (now_dt + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
            
            print(f"\n============================================================")
            print(f"🕐 NEW ANALYSIS CYCLE — [{now}]")
            print(f"============================================================")
            
            # --- 📊 FETCHING DATA ---
            print("\n📊 FETCHING DATA...")
            df_4h = fetch_binance_ohlcv(symbol, "4h", 500)
            df_1h = fetch_binance_ohlcv(symbol, "1h", 500)
            df_15m = fetch_binance_ohlcv(symbol, "15m", 500)
            df_daily = fetch_binance_ohlcv(symbol, "1d", 500)

            if df_4h.empty or df_1h.empty or df_15m.empty or df_daily.empty:
                print("\n⚠️ Skipping analysis cycle due to missing data. Retrying in 60s...")
                time.sleep(60)
                continue

            # Short-term data (1m and 5m) - only needed when run_st is enabled
            df_1m, df_5m = pd.DataFrame(), pd.DataFrame()
            if run_st:
                df_1m = fetch_binance_ohlcv(symbol, "1m", 100)
                df_5m = fetch_binance_ohlcv(symbol, "5m", 100)

                if df_1m.empty or df_5m.empty:
                    print("\n⚠️ Skipping short-term cycle due to missing 1m/5m data. Retrying in 60s...")
                    time.sleep(60)
                    continue

            current_price = df_15m['close'].iloc[-1]
            
            # --- 🤖 STATE MACHINE & MEMORY ---
            bot_state = load_bot_state()
            current_state = bot_state.get('state', 'IDLE')
            pending_signal = bot_state.get('pending_signal')
            active_trade = load_active_trade() # Live status from JSON

            # --- 🛡️ CIRCUIT BREAKER CHECK ---
            # Using both strategy logs as the source of truth for total P&L in live mode
            lt_exists = os.path.exists(BACKTEST_LOG_LIVE_LT)
            st_exists = os.path.exists(BACKTEST_LOG_LIVE_ST)
            lt_df = pd.read_csv(BACKTEST_LOG_LIVE_LT) if lt_exists else pd.DataFrame(columns=['pnl_pct'])
            st_df = pd.read_csv(BACKTEST_LOG_LIVE_ST) if st_exists else pd.DataFrame(columns=['pnl_pct'])
            combined_df = pd.concat([lt_df, st_df], ignore_index=True)
            current_pnl_sum = combined_df['pnl_pct'].sum() if not combined_df.empty else 0
            
            # 🛠️ FIX: If no live trades exist, reset peak equity to prevent stale data (e.g. from previous backtests)
            if combined_df.empty and bot_state.get('peak_equity', 0) > 0:
                print("📝 No live trades found. Synchronizing peak equity tracker...")
                bot_state['peak_equity'] = 0
                bot_state['circuit_breaker_until'] = 0 # Also clear the block timer
                save_bot_state(bot_state)

            is_blocked, remaining = check_circuit_breaker(bot_state, current_pnl_sum)
            if is_blocked:
                print(f"\n⚠️ ADVISORY: CIRCUIT BREAKER ACTIVE (15% Drawdown).")
                print(f"   [Bot would be blocked for {remaining/3600:.1f} more hours in Backtest Mode]")
            # 🔍 SIGNAL VALIDITY CHECK (Run before new analysis)
            if current_state == "SIGNAL_PENDING" and pending_signal:
                print(f"\n🔍 CHECKING VALIDITY OF PENDING {pending_signal['direction']} SIGNAL...")
                entry_price = pending_signal['entry']
                price_move_pct = abs(current_price - entry_price) / entry_price * 100
                
                is_stale = price_move_pct > 1.0
                is_sl_hit = (pending_signal['direction'] == "LONG" and current_price <= pending_signal['sl']) or \
                             (pending_signal['direction'] == "SHORT" and current_price >= pending_signal['sl'])
                
                if is_stale or is_sl_hit:
                    reason = "STALE (1% move)" if is_stale else "SL BREACHED"
                    print(f"  ❌ SIGNAL EXPIRED: {reason}")
                    update_signal_log(pending_signal['timestamp'], "EXPIRED", strategy="lt")
                    bot_state.update({"state": "IDLE", "pending_signal": None})
                    save_bot_state(bot_state)
                    current_state = "IDLE"
                    pending_signal = None
                else:
                    print(f"  ✅ SIGNAL STILL ACTIVE (Moved {price_move_pct:.2f}%)")

            # 🛡️ ACTIVE TRADE MONITORING
            if current_state == "TRADE_ACTIVE" and active_trade and active_trade.get('active'):
                print(f"\n🛡️ MONITORING ACTIVE {active_trade['direction']} TRADE")
                pnl_usd = current_price - active_trade['entry_price'] if active_trade['direction'] == "LONG" else active_trade['entry_price'] - current_price
                pnl_pct = (pnl_usd / active_trade['entry_price']) * 100
                print(f"  Entry: ${active_trade['entry_price']:,} | Current: ${current_price:,}")
                print(f"  P&L: ${pnl_usd:,.2f} ({pnl_pct:+.2f}%)")
                
                is_sl_hit = (active_trade['direction'] == "LONG" and current_price <= active_trade['stop_loss']) or \
                            (active_trade['direction'] == "SHORT" and current_price >= active_trade['stop_loss'])
                
                is_tp1_hit = not active_trade.get('tp1_hit') and (
                    (active_trade['direction'] == "LONG" and current_price >= active_trade['tp1']) or
                    (active_trade['direction'] == "SHORT" and current_price <= active_trade['tp1'])
                )
                
                is_tp2_hit = active_trade.get('tp1') and not active_trade.get('tp2_hit') and (
                    (active_trade['direction'] == "LONG" and current_price >= active_trade.get('tp2', float('inf'))) or
                    (active_trade['direction'] == "SHORT" and current_price <= active_trade.get('tp2', 0))
                )
                
                if is_sl_hit:
                    print(f"  🔴 STOP LOSS HIT at ${current_price:,}!")
                    # Build trade result for paper balance
                    trade_result = {
                        'timestamp_exit': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'direction': active_trade['direction'],
                        'entry_price': active_trade['entry_price'],
                        'exit_price': current_price,
                        'stop_loss': active_trade['stop_loss'],
                        'tp1': active_trade.get('tp1'),
                        'tp2': active_trade.get('tp2'),
                        'confluence_score': active_trade.get('confluence_score', 0),
                        'signal_reasons': active_trade.get('signal_reasons', []),
                        'tp1_hit': active_trade.get('tp1_hit', False),
                        'tp2_hit': False,
                        'exit_reason': "STOP_LOSS"
                    }
                    cumulative = update_paper_balance(trade_result)
                    log_trade_completion(active_trade, current_price, "STOP_LOSS", strategy="lt", cumulative_balance_after=cumulative)
                    clear_active_trade()
                    bot_state.update({"state": "TRADE_CLOSED", "close_reason": "STOP_LOSS", "close_time": time.time()})
                    save_bot_state(bot_state)
                    current_state = "TRADE_CLOSED"
                    active_trade = None
                elif is_tp2_hit:
                    print(f"  🔥 TP2 HIT at ${current_price:,}! FULL WIN.")
                    # Build trade result for paper balance
                    trade_result = {
                        'timestamp_exit': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'direction': active_trade['direction'],
                        'entry_price': active_trade['entry_price'],
                        'exit_price': current_price,
                        'stop_loss': active_trade['stop_loss'],
                        'tp1': active_trade.get('tp1'),
                        'tp2': active_trade.get('tp2'),
                        'confluence_score': active_trade.get('confluence_score', 0),
                        'signal_reasons': active_trade.get('signal_reasons', []),
                        'tp1_hit': active_trade.get('tp1_hit', False),
                        'tp2_hit': True,
                        'exit_reason': "TP2_HIT"
                    }
                    cumulative = update_paper_balance(trade_result)
                    log_trade_completion(active_trade, current_price, "TP2_HIT", strategy="lt", cumulative_balance_after=cumulative)
                    clear_active_trade()
                    bot_state.update({"state": "TRADE_CLOSED", "close_reason": "TP2_HIT", "close_time": time.time()})
                    save_bot_state(bot_state)
                    current_state = "TRADE_CLOSED"
                    active_trade = None
                elif is_tp1_hit:
                    print(f"  ✅ TP1 HIT at ${current_price:,}! Moving SL to breakeven.")
                    active_trade['tp1_hit'] = True
                    active_trade['stop_loss'] = active_trade['entry_price']
                    save_active_trade(active_trade)
                else:
                    print("  ⏳ No exits hit. Holding position...")

            # --- COOLDOWN CHECK ---
            if current_state == "TRADE_CLOSED":
                if time.time() - bot_state.get('close_time', 0) > 120:
                    print("  ✅ Cooldown finished. Returning to IDLE.")
                    bot_state.update({"state": "IDLE", "close_reason": None})
                    save_bot_state(bot_state)
                    current_state = "IDLE"

            # 🔁 PREVIOUS CYCLE CHECK
            prev_cycle = bot_state.get('prev_cycle')
            if prev_cycle:
                move_usd = current_price - prev_cycle['price']
                move_pct = (move_usd / prev_cycle['price']) * 100
                in_favor = "✅" if (prev_cycle['decision'] in ["LONG", "LEAN LONG"] and move_usd > 0) or \
                                   (prev_cycle['decision'] in ["SHORT", "LEAN SHORT"] and move_usd < 0) else "❌"
                print(f"\n🔁 PREVIOUS CYCLE CHECK: {prev_cycle['decision']} {in_favor} ({move_pct:+.2f}%)")
                prev_cycle['price_change'] = move_pct

            # --- 📍 ANALYSIS LAYER (LONG-TERM) ---
            score, reasons, base_score, market_structure, signals, tf_data, rsi_4h, macd_status_4h, macd_status_1h = \
                (None,) * 9
            if run_lt:
                print("\n📍 ANALYZING MARKET STATE (LT)...")
                score, reasons, base_score, market_structure, signals, tf_data, rsi_4h, macd_status_4h, macd_status_1h = \
                    analyze_market_state(df_4h, df_1h, df_15m, df_daily)
                print(f"\n🎯 CONFLUENCE SCORE: {score} (Base: {base_score})")
                if reasons: print(f"   Signals: {', '.join(reasons)}")
            else:
                print("\n📍 LT strategy disabled (--strategy st)")

            # --- 🚧 TRADE BLOCKING & SIGNAL LOGGING (LT) ---
            sl, tp1, tp2 = None, None, None
            rr_tp1, rr_tp2 = 0, 0

            if run_lt:
                if abs(score) >= 5:
                    direction = "LONG" if score > 0 else "SHORT"
                    sl, tp1, tp2 = calculate_trade_levels(direction, current_price, market_structure)
                    rr_tp1 = calculate_rr(current_price, sl, tp1)
                    rr_tp2 = calculate_rr(current_price, sl, tp2) if tp2 else 0

                if current_state == "TRADE_ACTIVE":
                    print(f"\n🔒 TRADE ACTIVE — No new signals.")
                elif current_state == "SIGNAL_PENDING" and pending_signal:
                    same_direction = (score > 0 and pending_signal['direction'] == "LONG") or \
                                     (score < 0 and pending_signal['direction'] == "SHORT")
                    if same_direction:
                        print(f"  ⚠️ SIGNAL STILL ACTIVE — Updating existing log.")
                        update_signal_log(pending_signal['timestamp'], "PENDING", refreshed=True, strategy="lt")
                        pending_signal.update({'refreshed': True, 'score': score})
                        bot_state['pending_signal'] = pending_signal
                        save_bot_state(bot_state)
                    else:
                        print(f"  ❌ SIGNAL EXPIRED — Score direction changed.")
                        update_signal_log(pending_signal['timestamp'], "EXPIRED", strategy="lt")
                        bot_state.update({"state": "IDLE", "pending_signal": None})
                        save_bot_state(bot_state)
                        current_state = "IDLE"
                elif current_state == "IDLE" and abs(score) >= 5:
                    # Removed 'if is_blocked: continue' to make circuit breaker advisory in live mode

                    direction = "LONG" if score > 0 else "SHORT"
                    sl, tp1, tp2 = calculate_trade_levels(direction, current_price, market_structure)

                    if sl is None:
                        print(f"\n⚠️ SIGNAL REJECTED: Risk exceeds 10% cap.")
                    else:
                        # Calculate RR ratios for display and logging
                        rr_tp1 = calculate_rr(current_price, sl, tp1)
                        rr_tp2 = calculate_rr(current_price, sl, tp2)

                        print(f"\n🚀 NEW SIGNAL GENERATED! (Score: {score})")
                        print(f"   Entry:  ${current_price:,.2f}")
                        print(f"   SL:     ${sl:,.2f} ({abs(sl-current_price)/current_price*100:.1f}%)")
                        print(f"   TP1:    ${tp1:,.2f} (RR: {rr_tp1})")
                        print(f"   TP2:    ${tp2:,.2f} (RR: {rr_tp2})")

                        current_state = "SIGNAL_PENDING"
                        pending_signal = {
                            'timestamp': now,
                            'direction': direction,
                            'entry': current_price,
                            'sl': sl, 'tp1': tp1, 'tp2': tp2,
                            'score': score, 'reasons': reasons
                        }
                        bot_state.update({"state": "SIGNAL_PENDING", "pending_signal": pending_signal})
                        save_bot_state(bot_state)
                        log_data = {
                            'timestamp': now, 'direction': pending_signal['direction'], 'score': score,
                            'decision': get_decision(score), 'entry': current_price,
                            'sl': sl, 'tp1': tp1, 'tp2': tp2, 'rr_tp1': rr_tp1, 'rr_tp2': rr_tp2,
                            'user_action': 'PENDING', 'reasons': reasons, 'structure_notes': f"SMA 200 {market_structure['sma200']['position']}"
                        }
                        log_signal(log_data, strategy="lt")

            # --- 🤖 AI ANALYSIS ---
            tf_summary = ""
            if run_lt:
                tf_summary = f"4H: RSI {rsi_4h:.1f}, Hist {macd_status_4h}, Signals: {signals['4h']}\n"
                tf_summary += f"1H: RSI {tf_data['1h']['rsi']:.1f}, MACD {macd_status_1h}, Signals: {signals['1h']}\n"
                tf_summary += f"15M: RSI {tf_data['15m']['rsi']:.1f}, Signals: {signals['15m']}\n"
                tf_summary += f"MARKET STRUCTURE: {json.dumps(market_structure)}"
            
            print("\n🤖 AI ANALYSIS...")
            analysis = analyze_signals(tf_summary, score, reasons, prev_cycle)
            
            # --- 🛡️ APPEND EXPLICIT TRADE LEVELS TO ANALYSIS ---
            if abs(score) >= 5:
                sl, tp1, tp2 = pending_signal['sl'], pending_signal['tp1'], pending_signal['tp2']
                setup_text = f"\n\n---\n🎯 **EXPLICIT TRADE SETUP**\n"
                setup_text += f"**ENTRY:**  ${pending_signal['entry']:,.2f}\n"
                setup_text += f"**SL:**     ${sl:,.2f} ({abs(sl-pending_signal['entry'])/pending_signal['entry'] * 100:.1f}%)\n"
                setup_text += f"**TP1:**    ${tp1:,.2f} (RR: {rr_tp1})\n"
                setup_text += f"**TP2:**    ${tp2:,.2f} (RR: {rr_tp2})"
                analysis += setup_text

            print("-" * 40)
            print(analysis)
            print("-" * 40)
            current_decision, current_entry, current_invalidation = parse_ai_response(analysis)
            
            # Prepare state for frontend
            paper_state = load_paper_balance()
            paper_state_st = {"balance": 0, "trades": [], "peak_balance": 0}
            st_active_trade = None
            if run_st:
                paper_state_st = load_paper_balance_st()
                st_active_trade = load_active_trade_st()
            full_state = {
                'now': now, 'next_refresh': next_refresh, 'price': current_price,
                'decision': current_decision, 'score': score, 'reasons': reasons,
                'analysis': analysis, 'entry': current_entry, 'invalidation': current_invalidation,
                'trade_setup': {
                    'sl': sl, 'tp1': tp1, 'tp2': tp2, 'rr_tp1': rr_tp1, 'rr_tp2': rr_tp2,
                    'risk_pct': abs(sl - current_price) / current_price * 100 if sl else 0
                } if abs(score) >= 5 else None,
                'active_trade': active_trade,
                'indicators': {
                    '4h': {'rsi': float(rsi_4h), 'macd_status': macd_status_4h},
                    '1h': {'rsi': float(tf_data['1h']['rsi']), 'macd_status': macd_status_1h},
                    '15m': {'rsi': float(tf_data['15m']['rsi'])}
                },
                'signals': signals,
                'market_structure': market_structure, 'prev_cycle': prev_cycle,
                'paper_balance': {
                    'balance': paper_state['balance'],
                    'peak_balance': paper_state['peak_balance'],
                    'total_trades': len(paper_state['trades'])
                },
                'short_term': {
                    'balance': paper_state_st['balance'],
                    'peak_balance': paper_state_st['peak_balance'],
                    'total_trades': len(paper_state_st['trades']),
                    'active_trade': st_active_trade
                }
            }
            # === SCALPING CYCLE (runs every iteration, ~1m cycle) ===
            if run_st and st_active_trade and st_active_trade.get('active'):
                # Monitor short-term trade
                st_direction = st_active_trade['direction']
                st_entry = st_active_trade['entry_price']
                st_sl = st_active_trade['stop_loss']
                st_tp = st_active_trade.get('take_profit')

                st_pnl_usd = current_price - st_entry if st_direction == "LONG" else st_entry - current_price
                st_pnl_pct = (st_pnl_usd / st_entry) * 100

                st_sl_hit = (st_direction == "LONG" and current_price <= st_sl) or \
                             (st_direction == "SHORT" and current_price >= st_sl)
                st_tp_hit = st_tp and (
                    (st_direction == "LONG" and current_price >= st_tp) or
                    (st_direction == "SHORT" and current_price <= st_tp)
                )

                if st_sl_hit:
                    print(f"  🔴 [SCALP] SL HIT at ${current_price:,}")
                    entry_time = datetime.strptime(st_active_trade['entry_time'], "%Y-%m-%d %H:%M:%S")
                    duration = (datetime.now() - entry_time).total_seconds() / 60
                    trade_result = {
                        'timestamp_exit': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'direction': st_direction,
                        'entry_price': st_entry,
                        'exit_price': current_price,
                        'stop_loss': st_sl,
                        'take_profit': st_tp,
                        'confluence_score': st_active_trade.get('confluence_score', 0),
                        'signal_reasons': st_active_trade.get('signal_reasons', []),
                        'exit_reason': "STOP_LOSS",
                        'duration_minutes': duration,
                        'pnl_pct': st_pnl_pct
                    }
                    cumulative = update_paper_balance_st(trade_result)
                    log_trade_completion(st_active_trade, current_price, "STOP_LOSS", strategy="st", cumulative_balance_after=cumulative)
                    clear_active_trade_st()
                    st_active_trade = None
                elif st_tp_hit:
                    print(f"  🔥 [SCALP] TP HIT at ${current_price:,}")
                    entry_time = datetime.strptime(st_active_trade['entry_time'], "%Y-%m-%d %H:%M:%S")
                    duration = (datetime.now() - entry_time).total_seconds() / 60
                    trade_result = {
                        'timestamp_exit': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'direction': st_direction,
                        'entry_price': st_entry,
                        'exit_price': current_price,
                        'stop_loss': st_sl,
                        'take_profit': st_tp,
                        'confluence_score': st_active_trade.get('confluence_score', 0),
                        'signal_reasons': st_active_trade.get('signal_reasons', []),
                        'exit_reason': "TAKE_PROFIT",
                        'duration_minutes': duration,
                        'pnl_pct': st_pnl_pct
                    }
                    cumulative = update_paper_balance_st(trade_result)
                    log_trade_completion(st_active_trade, current_price, "TAKE_PROFIT", strategy="st", cumulative_balance_after=cumulative)
                    clear_active_trade_st()
                    st_active_trade = None
                else:
                    print(f"  ⏳ [SCALP] Holding — {st_direction} @ ${st_entry:,} | P&L: {st_pnl_pct:+.2f}%")

            # Generate short-term signal if no active trade
            if run_st and st_active_trade is None:
                st_signal = generate_short_term_signal(df_1m, df_5m, df_15m)
                if st_signal:
                    print(f"\n  🚀 [SCALP] NEW SIGNAL: {st_signal['direction']} @ ${st_signal['entry_price']:,}")
                    print(f"     SL: ${st_signal['stop_loss']:,} | TP: ${st_signal.get('take_profit', 'N/A'):,}")
                    print(f"     Reasons: {', '.join(st_signal['signal_reasons'])}")
                    save_active_trade_st(st_signal)
                    st_active_trade = st_signal

            st_cycle_count += 1
            save_state(full_state)

            bot_state['prev_cycle'] = {
                'decision': current_decision, 'score': score, 'entry': current_entry,
                'invalidation': current_invalidation, 'price': current_price, 'timestamp': now
            }
            save_bot_state(bot_state)
            
            print("\n⏳ Next cycle in 15 minutes...")
            time.sleep(15 * 60)
            
        except KeyboardInterrupt:
            print("\n👋 Bot stopped.")
            break
        except Exception as e:
            print(f"⚠️ Error: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(60)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the trading bot in real-time.")
    parser.add_argument("--strategy", "-s", choices=["lt", "st", "all"], default="all",
                        help="Strategy to run: 'lt' (long-term), 'st' (short-term), 'all' (both, default)")
    args = parser.parse_args()
    run_bot(strategy=args.strategy)
