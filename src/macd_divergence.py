import pandas as pd
import numpy as np

def detect_macd_divergence(df):
    """
    Detects MACD Classic and Hidden divergences by walking histogram phases.
    A phase is a block of consecutive positive or negative histogram values.
    """
    signals = []
    hist = df['macd_hist'].values
    low = df['low'].values
    high = df['high'].values
    macd = df['macd'].values
    
    if len(df) < 50:
        return signals

    # Find phases
    phases = []
    current_phase = []
    for i in range(len(hist)):
        if i == 0:
            current_phase.append(i)
            continue
        
        # Change in sign
        if (hist[i] > 0 and hist[i-1] <= 0) or (hist[i] < 0 and hist[i-1] >= 0):
            phases.append(current_phase)
            current_phase = [i]
        else:
            current_phase.append(i)
    phases.append(current_phase)
    
    if len(phases) < 4:
        return signals

    for i in range(len(phases) - 1, 1, -1):
        p1 = phases[i-2] # Older block of same sign
        p2 = phases[i]   # Newer block of same sign
        
        if i >= len(phases): continue # Safety
        
        sign1 = np.sign(hist[p1[0]])
        sign2 = np.sign(hist[p2[0]])
        
        if sign1 != sign2 or sign1 == 0:
            continue
        
        # Peaks/Troughs
        if sign1 > 0: # Positive blocks -> Looking for Bearish Divergence
            # Peak in P1
            idx_p1 = p1[0] + np.argmax(hist[p1])
            peak_hist1 = hist[idx_p1]
            peak_price1 = high[idx_p1]
            
            # Peak in P2
            idx_p2 = p2[0] + np.argmax(hist[p2])
            peak_hist2 = hist[idx_p2]
            peak_price2 = high[idx_p2]
            
            # Classic Bearish: Higher High in Price, Lower High in MACD Hist
            if peak_price2 > peak_price1 and peak_hist2 < peak_hist1:
                size = "BIG" if (peak_price2 / peak_price1 > 1.01) else "SMALL"
                signals.append({"type": "Classic Bearish", "indicator": "MACD", "index": idx_p2, "size": size})
            
            # Hidden Bearish: Lower High in Price, Higher High in MACD Hist
            if peak_price2 < peak_price1 and peak_hist2 > peak_hist1:
                size = "BIG" if (peak_price1 / peak_price2 > 1.01) else "SMALL"
                signals.append({"type": "Hidden Bearish", "indicator": "MACD", "index": idx_p2, "size": size})

        else: # Negative blocks -> Looking for Bullish Divergence
            # Trough in P1
            idx_p1 = p1[0] + np.argmin(hist[p1])
            trough_hist1 = hist[idx_p1]
            trough_price1 = low[idx_p1]
            
            # Trough in P2
            idx_p2 = p2[0] + np.argmin(hist[p2])
            trough_hist2 = hist[idx_p2]
            trough_price2 = low[idx_p2]
            
            # Classic Bullish: Lower Low in Price, Higher Low in MACD Hist
            if trough_price2 < trough_price1 and trough_hist2 > trough_hist1:
                size = "BIG" if (trough_price1 / trough_price2 > 1.01) else "SMALL"
                signals.append({"type": "Classic Bullish", "indicator": "MACD", "index": idx_p2, "size": size})
            
            # Hidden Bullish: Higher Low in Price, Lower Low in MACD Hist
            if trough_price2 > trough_price1 and trough_hist2 < trough_hist1:
                size = "BIG" if (trough_price2 / trough_price1 > 1.01) else "SMALL"
                signals.append({"type": "Hidden Bullish", "indicator": "MACD", "index": idx_p2, "size": size})
                
    return signals
                
    return signals
