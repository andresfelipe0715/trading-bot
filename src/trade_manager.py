import json
import os
import shutil
import time
from datetime import datetime

LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
ACTIVE_TRADE_FILE = os.path.join(LOGS_DIR, "active_trade.json")
BACKTEST_LOG_FILE = os.path.join(LOGS_DIR, "backtest_log.csv")
BACKTEST_LOG_LIVE = os.path.join(LOGS_DIR, "backtest_log_live.csv")
SIGNAL_LOG_FILE = os.path.join(LOGS_DIR, "signal_log.csv")
BOT_STATE_FILE = os.path.join(LOGS_DIR, "bot_state.json")
PAPER_BALANCE_FILE = os.path.join(LOGS_DIR, "paper_balance.json")
PAPER_BALANCE_FILE_BT = os.path.join(LOGS_DIR, "paper_balance_backtest.json")

# Strategy-separated log files
BACKTEST_LOG_LIVE_LT = os.path.join(LOGS_DIR, "backtest_log_live_lt.csv")  # Long-term (Strategy A)
BACKTEST_LOG_LIVE_ST = os.path.join(LOGS_DIR, "backtest_log_live_st.csv")  # Short-term (Strategy B)
SIGNAL_LOG_LT = os.path.join(LOGS_DIR, "signal_log_lt.csv")
SIGNAL_LOG_ST = os.path.join(LOGS_DIR, "signal_log_st.csv")

PAPER_BALANCE_FILE_ST = os.path.join(LOGS_DIR, "paper_balance_short.json")
PAPER_BALANCE_FILE_LT = os.path.join(LOGS_DIR, "paper_balance_long.json")

def calculate_trade_levels(direction, current_price, market_structure):
    """
    Calculates SL, TP1, and TP2 based on structural rules.
    Rule 1: SL is 0.3% beyond invalidation level (nearest S/R).
    Rule 2: TP1 is nearest MEDIUM/STRONG level.
    Rule 3: TP2 is next level beyond TP1.
    Rule 4: Min SL distance is 0.2%.
    """
    sl = None
    tp1 = None
    tp2 = None
    
    levels_4h = market_structure.get('4h_levels', {})
    levels_daily = market_structure.get('daily_levels', {})
    
    all_res = levels_4h.get('resistances', []) + levels_daily.get('resistances', [])
    all_sup = levels_4h.get('supports', []) + levels_daily.get('supports', [])
    
    # Sort by proximity
    all_res.sort(key=lambda x: x['price'])
    all_sup.sort(key=lambda x: x['price'], reverse=True)
    
    if direction == "SHORT":
        # SL: 0.3% above nearest resistance
        if all_res:
            nearest_res = all_res[0]['price']
            sl = nearest_res * 1.003
            # Min SL 0.2%
            if (sl - current_price) / current_price < 0.002:
                sl = current_price * 1.002
        
        # TP1: Nearest MEDIUM/STRONG support
        strong_sups = [s for s in all_sup if s['strength'] in ['MEDIUM', 'STRONG']]
        if strong_sups:
            tp1 = strong_sups[0]['price']
        elif all_sup:
            tp1 = all_sup[0]['price'] # Fallback to weak
            
        # TP2: Next support level
        if tp1:
            next_sups = [s for s in all_sup if s['price'] < tp1]
            if next_sups:
                tp2 = next_sups[0]['price']
                # Limit TP2 to 15% distance max
                if (current_price - tp2) / current_price > 0.15:
                    tp2 = None
                    
    elif direction == "LONG":
        # SL: 0.3% below nearest support
        if all_sup:
            nearest_sup = all_sup[0]['price']
            sl = nearest_sup * 0.997
            # Min SL 0.2%
            if (current_price - sl) / current_price < 0.002:
                sl = current_price * 0.998
        
        # TP1: Nearest MEDIUM/STRONG resistance
        strong_res = [r for r in all_res if r['strength'] in ['MEDIUM', 'STRONG']]
        if strong_res:
            tp1 = strong_res[0]['price']
        elif all_res:
            tp1 = all_res[0]['price']
            
        # TP2: Next resistance level
        if tp1:
            next_res = [r for r in all_res if r['price'] > tp1]
            if next_res:
                tp2 = next_res[0]['price']
                if (tp2 - current_price) / current_price > 0.15:
                    tp2 = None

    # --- 🛡️ RISK MANAGEMENT CAP (10%) ---
    MAX_SL_PCT = 0.10
    if sl:
        risk_pct = abs(current_price - sl) / current_price
        if risk_pct > MAX_SL_PCT:
            # print(f"  🛑 Trade Skipped: Risk too high ({risk_pct*100:.1f}%)")
            return None, None, None

    # Final rounding to 2 decimal places
    sl = round(sl, 2) if sl else None
    tp1 = round(tp1, 2) if tp1 else None
    tp2 = round(tp2, 2) if tp2 else None
    
    return sl, tp1, tp2

def calculate_rr(entry, sl, tp):
    if not entry or not sl or not tp or entry == sl:
        return 0
    risk = abs(entry - sl)
    reward = abs(tp - entry)
    return round(reward / risk, 2)

def save_active_trade(trade_data):
    """Saves active trade state atomically."""
    temp_file = ACTIVE_TRADE_FILE + ".tmp"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(trade_data, f, indent=2)
    shutil.move(temp_file, ACTIVE_TRADE_FILE)

def load_active_trade():
    """Loads active trade state."""
    if not os.path.exists(ACTIVE_TRADE_FILE):
        return None
    try:
        with open(ACTIVE_TRADE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return None

def clear_active_trade():
    if os.path.exists(ACTIVE_TRADE_FILE):
        os.remove(ACTIVE_TRADE_FILE)

def save_bot_state(state):
    """Saves the bot's logical state (IDLE, SIGNAL_PENDING, etc.) atomically."""
    temp_file = BOT_STATE_FILE + ".tmp"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=2)
    shutil.move(temp_file, BOT_STATE_FILE)

def load_bot_state():
    """Loads the bot's logical state."""
    if not os.path.exists(BOT_STATE_FILE):
        return {
            "state": "IDLE", 
            "pending_signal": None, 
            "last_update": time.time(),
            "peak_equity": 0,
            "current_equity": 0,
            "circuit_breaker_until": 0
        }
    try:
        with open(BOT_STATE_FILE, 'r', encoding='utf-8') as f:
            state = json.load(f)
            # Ensure new keys exist
            if "peak_equity" not in state: state["peak_equity"] = 0
            if "current_equity" not in state: state["current_equity"] = 0
            if "circuit_breaker_until" not in state: state["circuit_breaker_until"] = 0
            return state
    except:
        return {"state": "IDLE", "pending_signal": None, "last_update": time.time(), "peak_equity": 0, "current_equity": 0, "circuit_breaker_until": 0}

def check_circuit_breaker(state, current_pnl_sum, now_ts=None, skip_save=False):
    """
    Checks if we are in a 15% drawdown from peak.
    Returns: (is_blocked, remaining_seconds)
    """
    now = now_ts if now_ts else time.time()
    
    # Update equity tracking
    state["current_equity"] = current_pnl_sum
    if state["current_equity"] > state["peak_equity"]:
        state["peak_equity"] = state["current_equity"]
        
    drawdown = state["peak_equity"] - state["current_equity"]
    
    # If drawdown > 15% and not already blocked
    if drawdown >= 15.0 and state["circuit_breaker_until"] < now:
        state["circuit_breaker_until"] = now + (48 * 3600) # 48 hours
        if not skip_save:
            save_bot_state(state)
        
    is_blocked = now < state.get("circuit_breaker_until", 0)
    remaining = max(0, state.get("circuit_breaker_until", 0) - now)
    
    return is_blocked, remaining

def update_signal_log(timestamp, new_status, refreshed=False, strategy="lt"):
    """Updates an existing entry in signal_log.csv (strategy-separated)."""
    signal_file = SIGNAL_LOG_LT if strategy == "lt" else SIGNAL_LOG_ST
    if not os.path.exists(signal_file):
        return

    rows = []
    updated = False
    with open(signal_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
        if not lines: return
        headers = lines[0]
        for line in lines[1:]:
            cols = line.strip().split(',')
            if len(cols) > 11 and cols[0] == timestamp:
                cols[11] = new_status  # user_action column
                if refreshed:
                    cols[0] = str(datetime.now())  # Update timestamp
                updated = True
            rows.append(",".join(cols))

    if updated:
        with open(signal_file, 'w', encoding='utf-8') as f:
            f.write(headers)
            for row in rows:
                f.write(row + "\n")

def log_signal(signal_data, strategy="lt"):
    """Logs generated signal to signal_log.csv (strategy-separated)."""
    signal_file = SIGNAL_LOG_LT if strategy == "lt" else SIGNAL_LOG_ST
    headers = [
        "timestamp", "direction", "confluence_score", "decision", "entry_price",
        "sl_price", "tp1_price", "tp2_price", "rr_tp1", "rr_tp2", "user_action",
        "signal_reasons", "market_structure_notes", "strategy"
    ]
    file_exists = os.path.exists(signal_file)
    with open(signal_file, 'a', encoding='utf-8') as f:
        if not file_exists:
            f.write(",".join(headers) + "\n")

        row = [
            str(datetime.now()),
            signal_data.get('direction', 'WAIT'),
            str(signal_data.get('score', 0)),
            signal_data.get('decision', 'WAIT'),
            str(signal_data.get('entry', 0)),
            str(signal_data.get('sl', 0)),
            str(signal_data.get('tp1', 0)),
            str(signal_data.get('tp2', 0)),
            str(signal_data.get('rr_tp1', 0)),
            str(signal_data.get('rr_tp2', 0)),
            signal_data.get('user_action', 'UNKNOWN'),
            "|".join(signal_data.get('reasons', [])).replace(",", ";"),
            signal_data.get('structure_notes', '').replace(",", ";"),
            strategy
        ]
        f.write(",".join(row) + "\n")

def log_trade_completion(trade, exit_price, exit_reason, strategy="lt", cumulative_balance_after=None):
    """Logs completion of a trade (strategy-separated)."""
    log_file = BACKTEST_LOG_LIVE_LT if strategy == "lt" else BACKTEST_LOG_LIVE_ST
    headers = [
        "timestamp_entry", "timestamp_exit", "direction", "entry_price", "sl_price",
        "tp1_price", "tp2_price", "exit_price", "exit_reason", "pnl_pct", "rr_achieved",
        "confluence_score", "signal_reasons", "tp1_hit", "tp2_hit", "sl_hit",
        "timeframes_aligned", "market_structure_notes", "duration_minutes",
        "cumulative_balance_after", "strategy"
    ]
    file_exists = os.path.exists(log_file)

    entry_time = datetime.strptime(trade['entry_time'], "%Y-%m-%d %H:%M:%S")
    exit_time = datetime.now()
    duration = (exit_time - entry_time).total_seconds() / 60

    # Calculate P&L
    if trade['direction'] == "LONG":
        pnl_pct = (exit_price - trade['entry_price']) / trade['entry_price'] * 100
    else:
        pnl_pct = (trade['entry_price'] - exit_price) / trade['entry_price'] * 100

    risk = abs(trade['entry_price'] - trade['stop_loss'])
    reward = abs(exit_price - trade['entry_price'])
    rr_achieved = round(reward / risk, 2) if risk > 0 else 0

    with open(log_file, 'a', encoding='utf-8') as f:
        if not file_exists:
            f.write(",".join(headers) + "\n")

        row = [
            trade['entry_time'],
            exit_time.strftime("%Y-%m-%d %H:%M:%S"),
            trade['direction'],
            str(trade['entry_price']),
            str(trade['stop_loss']),
            str(trade.get('tp1', trade.get('take_profit', 0))),
            str(trade.get('tp2', 0)),
            str(exit_price),
            exit_reason,
            f"{pnl_pct:.2f}",
            str(rr_achieved),
            str(trade['confluence_score']),
            "|".join(trade['signal_reasons']).replace(",", ";"),
            str(trade.get('tp1_hit', False)),
            str(trade.get('tp2_hit', False)),
            str(exit_reason == "STOP_LOSS"),
            "TODO",  # alignment
            "TODO",  # structure notes
            f"{duration:.1f}",
            f"{cumulative_balance_after:.2f}" if cumulative_balance_after is not None else "",
            strategy
        ]
        f.write(",".join(row) + "\n")


# === PAPER TRADING BALANCE FUNCTIONS ===

def load_paper_balance(balance_file=None):
    """Load paper trading balance state. Defaults to live balance file."""
    if balance_file is None:
        balance_file = PAPER_BALANCE_FILE
    if not os.path.exists(balance_file):
        return {"balance": 100.0, "trades": [], "peak_balance": 100.0}
    try:
        with open(balance_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {"balance": 100.0, "trades": [], "peak_balance": 100.0}


def save_paper_balance(state, balance_file=None):
    """Save paper balance state atomically. Defaults to live balance file."""
    if balance_file is None:
        balance_file = PAPER_BALANCE_FILE
    temp_file = balance_file + ".tmp"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=2)
    shutil.move(temp_file, balance_file)


def update_paper_balance(trade_result, balance_file=None):
    """
    Apply P&L from a completed trade to the paper balance.
    trade_result: dict with 'pnl_pct', 'direction', 'exit_reason', etc.
    balance_file: optional custom balance file (for backtest vs live separation)
    Returns the new cumulative balance.
    """
    state = load_paper_balance(balance_file)

    # Calculate P&L in dollars (balance is in dollars)
    pnl_pct = trade_result.get('pnl_pct', 0)
    pnl_dollars = state['balance'] * (pnl_pct / 100)

    # Update balance
    state['balance'] += pnl_dollars

    # Track peak balance
    if state['balance'] > state['peak_balance']:
        state['peak_balance'] = state['balance']

    # Record trade
    # Ensure timestamp is JSON-serializable (handle pandas Timestamp)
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

    save_paper_balance(state, balance_file)
    return state['balance']
