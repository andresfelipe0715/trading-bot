import numpy as np

def detect_rsi_divergence(df, window=60, pivot_lookback=5):
    """
    Detects RSI divergences using pivot detection.
    window: range window to look for previous pivot (5-60)
    pivot_lookback: bars to confirm a pivot (left and right)
    """
    signals = []
    low = df['low'].values
    high = df['high'].values
    rsi = df['rsi'].values
    
    if len(df) < window + pivot_lookback:
        return signals

    def is_pivot_low(idx):
        if idx < pivot_lookback or idx >= len(rsi) - pivot_lookback: return False
        val = rsi[idx]
        for j in range(1, pivot_lookback + 1):
            if rsi[idx-j] <= val or rsi[idx+j] <= val:
                return False
        return True

    def is_pivot_high(idx):
        if idx < pivot_lookback or idx >= len(rsi) - pivot_lookback: return False
        val = rsi[idx]
        for j in range(1, pivot_lookback + 1):
            if rsi[idx-j] >= val or rsi[idx+j] >= val:
                return False
        return True

    # Find latest confirmed pivot
    for i in range(len(rsi) - pivot_lookback - 1, len(rsi) - pivot_lookback - 10, -1):
        if i < 0: break
        
        # Bullish Divergence (Pivot Lows)
        if is_pivot_low(i):
            current_rsi = rsi[i]
            current_low = low[i]
            
            # Search for previous pivot low in window
            for prev_idx in range(i - pivot_lookback, max(0, i - window), -1):
                if is_pivot_low(prev_idx):
                    prev_rsi = rsi[prev_idx]
                    prev_low = low[prev_idx]
                    
                    # Classic Bullish: Lower Low in Price, Higher Low in RSI
                    if current_low < prev_low and current_rsi > prev_rsi:
                        size = "BIG" if (prev_low / current_low > 1.01) else "SMALL"
                        signals.append({"type": "Classic Bullish", "indicator": "RSI", "index": i, "size": size})
                        break
                    
                    # Hidden Bullish: Higher Low in Price, Lower Low in RSI
                    if current_low > prev_low and current_rsi < prev_rsi:
                        size = "BIG" if (current_low / prev_low > 1.01) else "SMALL"
                        signals.append({"type": "Hidden Bullish", "indicator": "RSI", "index": i, "size": size})
                        break
        
        # Bearish Divergence (Pivot Highs)
        if is_pivot_high(i):
            current_rsi = rsi[i]
            current_high = high[i]
            
            # Search for previous pivot high in window
            for prev_idx in range(i - pivot_lookback, max(0, i - window), -1):
                if is_pivot_high(prev_idx):
                    prev_rsi = rsi[prev_idx]
                    prev_high = high[prev_idx]
                    
                    # Classic Bearish: Higher High in Price, Lower High in RSI
                    if current_high > prev_high and current_rsi < prev_rsi:
                        size = "BIG" if (current_high / prev_high > 1.01) else "SMALL"
                        signals.append({"type": "Classic Bearish", "indicator": "RSI", "index": i, "size": size})
                        break
                    
                    # Hidden Bearish: Lower High in Price, Higher High in RSI
                    if current_high < prev_high and current_rsi > prev_rsi:
                        size = "BIG" if (prev_high / current_high > 1.01) else "SMALL"
                        signals.append({"type": "Hidden Bearish", "indicator": "RSI", "index": i, "size": size})
                        break
                        
    return signals
