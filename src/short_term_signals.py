"""
Short-term scalping signals for 1m-15m candles.
Generates EMA crossover, RSI OB/OS, and breakout signals with tight SL/TP levels.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from data import fetch_binance_ohlcv


# === EMA CALCULATIONS ===

def calculate_ema(df, length):
    """Calculate EMA for a given length."""
    return df['close'].ewm(span=length, adjust=False).mean()


def calculate_emas(df):
    """Calculate fast (9) and slow (21) EMAs."""
    df = df.copy()
    df['ema_9'] = calculate_ema(df, 9)
    df['ema_21'] = calculate_ema(df, 21)
    return df


def detect_ema_crossover(df):
    """
    Detect EMA crossover signals.
    Returns: (direction, crossover_type) or (None, None)
    - LONG: 9 EMA crosses above 21 EMA
    - SHORT: 9 EMA crosses below 21 EMA
    """
    if len(df) < 3:
        return None, None

    ema_9 = df['ema_9'].values
    ema_21 = df['ema_21'].values

    # Check for crossover in the last 2 candles
    for i in range(len(ema_9) - 2, len(ema_9)):
        idx = i
        prev_idx = i - 1

        # Bullish crossover: 9 EMA crosses above 21 EMA
        if ema_9[idx] > ema_21[idx] and ema_9[prev_idx] <= ema_21[prev_idx]:
            return "LONG", "EMA_BULLISH_CROSSOVER"

        # Bearish crossover: 9 EMA crosses below 21 EMA
        if ema_9[idx] < ema_21[idx] and ema_9[prev_idx] >= ema_21[prev_idx]:
            return "SHORT", "EMA_BEARISH_CROSSOVER"

    return None, None


# === RSI CALCULATIONS ===

def calculate_rsi(df, length=14):
    """Calculate RSI indicator."""
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=length).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=length).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def detect_rsi_ob_os(df):
    """
    Detect RSI overbought/oversold conditions.
    Returns: (direction, rsi_value) or (None, None)
    - RSI < 30 = Oversold = Bullish (LONG)
    - RSI > 70 = Overbought = Bearish (SHORT)
    """
    if len(df) < 14 or pd.isna(df['rsi'].iloc[-1]):
        return None, None

    rsi = df['rsi'].iloc[-1]

    if rsi < 30:
        return "LONG", rsi
    elif rsi > 70:
        return "SHORT", rsi

    return None, rsi


# === BREAKOUT DETECTION ===

def calculate_swing_highs_lows(df, lookback=5):
    """
    Calculate swing highs and lows using lookback period.
    Uses 5-bar swing as specified.
    """
    if len(df) < lookback + 1:
        return None, None

    highs = df['high'].values
    lows = df['low'].values

    # Current swing high: highest high in last lookback bars (excluding current)
    recent_highs = highs[-(lookback + 1):-1]
    recent_lows = lows[-(lookback + 1):-1]

    swing_high = np.max(recent_highs)
    swing_low = np.min(recent_lows)

    return swing_high, swing_low


def detect_breakout(df, lookback=5):
    """
    Detect price breakouts using 5-bar swing high/low.
    Returns: (direction, breakout_price) or (None, None)
    - LONG: Price breaks above recent swing high
    - SHORT: Price breaks below recent swing low
    """
    if len(df) < lookback + 1:
        return None, None

    current_price = df['close'].iloc[-1]
    current_high = df['high'].iloc[-1]
    current_low = df['low'].iloc[-1]

    swing_high, swing_low = calculate_swing_highs_lows(df, lookback)

    if swing_high is None or swing_low is None:
        return None, None

    # Check for breakout with small buffer (0.05% buffer to confirm break)
    buffer = current_price * 0.0005

    if current_high > swing_high + buffer:
        return "LONG", swing_high
    elif current_low < swing_low - buffer:
        return "SHORT", swing_low

    return None, None


# === TRADE LEVEL GENERATION ===

def generate_trade_levels(direction, entry_price):
    """
    Generate SL, TP1 and TP2 for scalping trades.
    Rules:
    - SL: 0.15% beyond entry (tight for scalping)
    - TP1: 0.2% above entry (first target)
    - TP2: 0.4% above entry (second target)
    """
    sl_pct = 0.0015  # 0.15% stop loss
    tp1_pct = 0.002  # 0.2% first target
    tp2_pct = 0.004  # 0.4% second target

    if direction == "LONG":
        sl = entry_price * (1 - sl_pct)
        tp1 = entry_price * (1 + tp1_pct)
        tp2 = entry_price * (1 + tp2_pct)
    elif direction == "SHORT":
        sl = entry_price * (1 + sl_pct)
        tp1 = entry_price * (1 - tp1_pct)
        tp2 = entry_price * (1 - tp2_pct)
    else:
        return None, None, None

    # Round to 2 decimal places
    sl = round(sl, 2)
    tp1 = round(tp1, 2)
    tp2 = round(tp2, 2)

    return sl, tp1, tp2


# === SIGNAL GENERATION ===

def generate_short_term_signal(df_1m, df_5m, df_15m):
    """
    Main function to generate short-term trading signals.
    Combines EMA crossover, RSI OB/OS, and breakout detection.

    Args:
        df_1m: DataFrame with 1m candle data
        df_5m: DataFrame with 5m candle data
        df_15m: DataFrame with 15m candle data

    Returns:
        dict: Trade signal with direction, levels, and reasons
              or None if no signal
    """
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    current_price = df_1m['close'].iloc[-1]

    signals = []
    reasons = []

    # === 1M ANALYSIS ===
    df_1m = calculate_emas(df_1m)
    df_1m['rsi'] = calculate_rsi(df_1m)

    ema_dir_1m, ema_reason_1m = detect_ema_crossover(df_1m)
    rsi_dir_1m, rsi_val_1m = detect_rsi_ob_os(df_1m)
    breakout_dir_1m, breakout_price_1m = detect_breakout(df_1m)

    # === 5M ANALYSIS ===
    df_5m = calculate_emas(df_5m)
    df_5m['rsi'] = calculate_rsi(df_5m)

    ema_dir_5m, ema_reason_5m = detect_ema_crossover(df_5m)
    rsi_dir_5m, rsi_val_5m = detect_rsi_ob_os(df_5m)
    breakout_dir_5m, breakout_price_5m = detect_breakout(df_5m)

    # === 15M ANALYSIS ===
    df_15m = calculate_emas(df_15m)
    df_15m['rsi'] = calculate_rsi(df_15m)

    ema_dir_15m, ema_reason_15m = detect_ema_crossover(df_15m)
    rsi_dir_15m, rsi_val_15m = detect_rsi_ob_os(df_15m)
    breakout_dir_15m, breakout_price_15m = detect_breakout(df_15m)

    # === COLLECT BULLISH SIGNALS ===
    bullish_score = 0
    if ema_dir_1m == "LONG":
        bullish_score += 2
        signals.append(("1M", "LONG", ema_reason_1m))
        reasons.append(f"1M {ema_reason_1m}")
    if ema_dir_5m == "LONG":
        bullish_score += 3
        signals.append(("5M", "LONG", ema_reason_5m))
        reasons.append(f"5M {ema_reason_5m}")
    if rsi_dir_1m == "LONG":
        bullish_score += 1
        signals.append(("1M", "LONG", f"RSI Oversold ({rsi_val_1m:.1f})"))
        reasons.append(f"1M RSI Oversold ({rsi_val_1m:.1f})")
    if rsi_dir_5m == "LONG":
        bullish_score += 2
        signals.append(("5M", "LONG", f"RSI Oversold ({rsi_val_5m:.1f})"))
        reasons.append(f"5M RSI Oversold ({rsi_val_5m:.1f})")
    if breakout_dir_1m == "LONG":
        bullish_score += 2
        signals.append(("1M", "LONG", f"Breakout above {breakout_price_1m:.2f}"))
        reasons.append(f"1M Breakout above {breakout_price_1m:.2f}")
    if breakout_dir_5m == "LONG":
        bullish_score += 3
        signals.append(("5M", "LONG", f"Breakout above {breakout_price_5m:.2f}"))
        reasons.append(f"5M Breakout above {breakout_price_5m:.2f}")

    # === COLLECT BEARISH SIGNALS ===
    bearish_score = 0
    if ema_dir_1m == "SHORT":
        bearish_score += 2
        signals.append(("1M", "SHORT", ema_reason_1m))
        reasons.append(f"1M {ema_reason_1m}")
    if ema_dir_5m == "SHORT":
        bearish_score += 3
        signals.append(("5M", "SHORT", ema_reason_5m))
        reasons.append(f"5M {ema_reason_5m}")
    if rsi_dir_1m == "SHORT":
        bearish_score += 1
        signals.append(("1M", "SHORT", f"RSI Overbought ({rsi_val_1m:.1f})"))
        reasons.append(f"1M RSI Overbought ({rsi_val_1m:.1f})")
    if rsi_dir_5m == "SHORT":
        bearish_score += 2
        signals.append(("5M", "SHORT", f"RSI Overbought ({rsi_val_5m:.1f})"))
        reasons.append(f"5M RSI Overbought ({rsi_val_5m:.1f})")
    if breakout_dir_1m == "SHORT":
        bearish_score += 2
        signals.append(("1M", "SHORT", f"Breakout below {breakout_price_1m:.2f}"))
        reasons.append(f"1M Breakout below {breakout_price_1m:.2f}")
    if breakout_dir_5m == "SHORT":
        bearish_score += 3
        signals.append(("5M", "SHORT", f"Breakout below {breakout_price_5m:.2f}"))
        reasons.append(f"5M Breakout below {breakout_price_5m:.2f}")

    # === DETERMINE FINAL SIGNAL ===
    # Require at least one real crossover (not just momentum/RSI/breakout)
    has_real_crossover = any("CROSSOVER" in r for r in reasons)

    direction = None
    if has_real_crossover and bullish_score >= 7 and bullish_score > bearish_score:
        direction = "LONG"
    elif has_real_crossover and bearish_score >= 7 and bearish_score > bullish_score:
        direction = "SHORT"

    if direction is None:
        return None

    # === GENERATE TRADE LEVELS ===
    sl, tp1, tp2 = generate_trade_levels(direction, current_price)

    # === BUILD TRADE DICTIONARY ===
    trade = {
        'direction': direction,
        'entry_price': round(current_price, 2),
        'entry_time': current_time,
        'stop_loss': sl,
        'tp1': tp1,
        'tp2': tp2,
        'confluence_score': max(bullish_score, bearish_score),
        'signal_reasons': reasons,
        'active': True
    }

    return trade


def get_signal_strength(df_1m, df_5m, df_15m):
    """
    Get current signal strength without generating a trade.
    Returns a dict with individual signal components for debugging/display.
    """
    result = {
        '1m': {},
        '5m': {},
        '15m': {},
        'summary': {}
    }

    # 1M
    df_1m = calculate_emas(df_1m.copy())
    df_1m['rsi'] = calculate_rsi(df_1m)
    result['1m']['ema_direction'], result['1m']['ema_reason'] = detect_ema_crossover(df_1m)
    result['1m']['rsi_direction'], result['1m']['rsi_value'] = detect_rsi_ob_os(df_1m)
    result['1m']['breakout_direction'], result['1m']['breakout_price'] = detect_breakout(df_1m)
    result['1m']['ema_9'] = round(df_1m['ema_9'].iloc[-1], 2)
    result['1m']['ema_21'] = round(df_1m['ema_21'].iloc[-1], 2)
    result['1m']['rsi'] = round(df_1m['rsi'].iloc[-1], 1)

    # 5M
    df_5m = calculate_emas(df_5m.copy())
    df_5m['rsi'] = calculate_rsi(df_5m)
    result['5m']['ema_direction'], result['5m']['ema_reason'] = detect_ema_crossover(df_5m)
    result['5m']['rsi_direction'], result['5m']['rsi_value'] = detect_rsi_ob_os(df_5m)
    result['5m']['breakout_direction'], result['5m']['breakout_price'] = detect_breakout(df_5m)
    result['5m']['ema_9'] = round(df_5m['ema_9'].iloc[-1], 2)
    result['5m']['ema_21'] = round(df_5m['ema_21'].iloc[-1], 2)
    result['5m']['rsi'] = round(df_5m['rsi'].iloc[-1], 1)

    # 15M
    df_15m = calculate_emas(df_15m.copy())
    df_15m['rsi'] = calculate_rsi(df_15m)
    result['15m']['ema_direction'], result['15m']['ema_reason'] = detect_ema_crossover(df_15m)
    result['15m']['rsi_direction'], result['15m']['rsi_value'] = detect_rsi_ob_os(df_15m)
    result['15m']['breakout_direction'], result['15m']['breakout_price'] = detect_breakout(df_15m)
    result['15m']['ema_9'] = round(df_15m['ema_9'].iloc[-1], 2)
    result['15m']['ema_21'] = round(df_15m['ema_21'].iloc[-1], 2)
    result['15m']['rsi'] = round(df_15m['rsi'].iloc[-1], 1)

    return result


if __name__ == "__main__":
    # Quick test with sample data
    print("Short-term signals module loaded successfully.")
    print("Use generate_short_term_signal(df_1m, df_5m, df_15m) to generate signals.")
    print("Use get_signal_strength(df_1m, df_5m, df_15m) to get current indicator values.")
