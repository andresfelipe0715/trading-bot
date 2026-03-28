def filter_signals(signals, last_index, timeframe_name):
    """
    Filters detected signals to only keep the most recent RSI and MACD divergence.
    Applies a 5-bar proximity check relative to the last bar.
    """
    proximity_limit = 5
    filtered = []
    
    # Sort by bar index, most recent first
    sorted_signals = sorted(signals, key=lambda x: x['index'], reverse=True)
    
    # Track most recent for each indicator
    most_recent_rsi = next((s for s in sorted_signals if s['indicator'] == 'RSI'), None)
    most_recent_macd = next((s for s in sorted_signals if s['indicator'] == 'MACD'), None)
    
    reporting = []

    def check_signal(signal, label):
        if not signal:
            reporting.append(f"{timeframe_name}: No {label} divergence within window")
            return None
        
        distance = last_index - signal['index']
        if distance <= proximity_limit:
            reporting.append(f"{timeframe_name}: {signal['type']} {label} (bar {signal['index']}, distance {distance}) ✅ within window → scored")
            return signal
        else:
            reporting.append(f"{timeframe_name}: {signal['type']} {label} (bar {signal['index']}, distance {distance}) ❌ too old → discarded")
            return None

    rsi_res = check_signal(most_recent_rsi, "RSI")
    macd_res = check_signal(most_recent_macd, "MACD")
    
    if rsi_res: filtered.append(rsi_res)
    if macd_res: filtered.append(macd_res)
    
    return filtered, reporting
