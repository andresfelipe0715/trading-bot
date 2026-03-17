import json
import os
import shutil
import time
from datetime import datetime

ACTIVE_TRADE_FILE = "active_trade.json"
BACKTEST_LOG_FILE = "backtest_log.csv"
SIGNAL_LOG_FILE = "signal_log.csv"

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
    with open(temp_file, 'w') as f:
        json.dump(trade_data, f, indent=2)
    shutil.move(temp_file, ACTIVE_TRADE_FILE)

def load_active_trade():
    """Loads active trade state."""
    if not os.path.exists(ACTIVE_TRADE_FILE):
        return None
    try:
        with open(ACTIVE_TRADE_FILE, 'r') as f:
            return json.load(f)
    except:
        return None

def clear_active_trade():
    if os.path.exists(ACTIVE_TRADE_FILE):
        os.remove(ACTIVE_TRADE_FILE)

def log_signal(signal_data):
    """Logs generated signal to signal_log.csv."""
    headers = [
        "timestamp", "direction", "confluence_score", "decision", "entry_price",
        "sl_price", "tp1_price", "tp2_price", "rr_tp1", "rr_tp2", "user_action",
        "signal_reasons", "market_structure_notes"
    ]
    file_exists = os.path.exists(SIGNAL_LOG_FILE)
    with open(SIGNAL_LOG_FILE, 'a') as f:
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
            signal_data.get('structure_notes', '').replace(",", ";")
        ]
        f.write(",".join(row) + "\n")

def log_trade_completion(trade, exit_price, exit_reason):
    """Logs completed trade to backtest_log.csv."""
    headers = [
        "timestamp_entry", "timestamp_exit", "direction", "entry_price", "sl_price",
        "tp1_price", "tp2_price", "exit_price", "exit_reason", "pnl_pct", "rr_achieved",
        "confluence_score", "signal_reasons", "tp1_hit", "tp2_hit", "sl_hit",
        "timeframes_aligned", "market_structure_notes", "duration_minutes"
    ]
    file_exists = os.path.exists(BACKTEST_LOG_FILE)
    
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
    
    with open(BACKTEST_LOG_FILE, 'a') as f:
        if not file_exists:
            f.write(",".join(headers) + "\n")
            
        row = [
            trade['entry_time'],
            exit_time.strftime("%Y-%m-%d %H:%M:%S"),
            trade['direction'],
            str(trade['entry_price']),
            str(trade['stop_loss']),
            str(trade['tp1']),
            str(trade.get('tp2', 0)),
            str(exit_price),
            exit_reason,
            f"{pnl_pct:.2f}",
            str(rr_achieved),
            str(trade['confluence_score']),
            "|".join(trade['signal_reasons']).replace(",", ";"),
            str(trade['tp1_hit']),
            str(trade['tp2_hit']),
            str(exit_reason == "STOP_LOSS"),
            "TODO", # alignment
            "TODO", # structure notes
            f"{duration:.1f}"
        ]
        f.write(",".join(row) + "\n")
