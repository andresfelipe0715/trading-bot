import pandas as pd
import numpy as np

def detect_pivots(df, window=2):
    """
    Detects pivot highs and lows in a OHLCV DataFrame.
    A pivot high is confirmed when a candle's high is higher than the N candles on each side of it.
    A pivot low is confirmed when a candle's low is lower than the N candles on each side of it.
    """
    pivot_highs = []
    pivot_lows = []
    
    # Needs at least 2*window + 1 candles
    if len(df) < 2 * window + 1:
        return pivot_highs, pivot_lows
        
    highs = df['high'].values
    lows = df['low'].values
    
    for i in range(window, len(df) - window):
        # Current high is higher than all within window
        is_high = True
        for j in range(i - window, i + window + 1):
            if i == j: continue
            if highs[i] <= highs[j]:
                is_high = False
                break
        if is_high:
            pivot_highs.append(highs[i])
            
        # Current low is lower than all within window
        is_low = True
        for j in range(i - window, i + window + 1):
            if i == j: continue
            if lows[i] >= lows[j]:
                is_low = False
                break
        if is_low:
            pivot_lows.append(lows[i])
            
    return pivot_highs, pivot_lows

def cluster_levels(pivots, threshold_pct=0.5):
    """
    Clusters price levels that are within a percentage threshold of each other.
    Returns a list of dictionaries with average price and touch count (strength).
    """
    if not pivots:
        return []
        
    pivots.sort()
    clusters = []
    
    if len(pivots) > 0:
        current_cluster = [pivots[0]]
        
        for i in range(1, len(pivots)):
            # If within threshold_pct of the cluster average, add to cluster
            avg = sum(current_cluster) / len(current_cluster)
            diff_pct = abs(pivots[i] - avg) / avg * 100
            
            if diff_pct <= threshold_pct:
                current_cluster.append(pivots[i])
            else:
                clusters.append({
                    'price': sum(current_cluster) / len(current_cluster),
                    'count': len(current_cluster)
                })
                current_cluster = [pivots[i]]
        
        # Add the last cluster
        clusters.append({
            'price': sum(current_cluster) / len(current_cluster),
            'count': len(current_cluster)
        })
        
    # Only keep levels with at least 2 touches
    significant_levels = [c for c in clusters if c['count'] >= 2]
    
    # Attach labels based on count
    for level in significant_levels:
        if level['count'] == 2:
            level['strength'] = "WEAK"
        elif level['count'] == 3:
            level['strength'] = "MEDIUM"
        else:
            level['strength'] = "STRONG"
            
    return significant_levels

def get_sr_levels(df, timeframe_label):
    """
    Higher level function to get S/R levels for a given timeframe.
    Returns support and resistance levels sorted by proximity to current price.
    """
    current_price = df['close'].iloc[-1]
    
    # 1. Detect pivots
    p_highs, p_lows = detect_pivots(df, window=2)
    
    # 2. Cluster all pivots together
    all_pivots = p_highs + p_lows
    levels = cluster_levels(all_pivots, threshold_pct=0.5)
    
    # 3. Categorize into Support and Resistance based on current price
    resistances = [l for l in levels if l['price'] > current_price]
    supports = [l for l in levels if l['price'] < current_price]
    
    # 4. Sort by proximity
    resistances.sort(key=lambda x: x['price'] - current_price)
    supports.sort(key=lambda x: current_price - x['price'])
    
    # 5. Keep required number of levels
    if "daily" in timeframe_label.lower():
        resistances = resistances[:2]
        supports = supports[:2]
        for l in resistances + supports:
            l['label'] = "MAJOR"
    else:
        resistances = resistances[:3]
        supports = supports[:3]
        for l in resistances + supports:
            l['label'] = "NORMAL"
            
    # Calculate distance percentage
    for l in resistances + supports:
        l['dist_pct'] = abs(l['price'] - current_price) / current_price * 100
        
    return {
        'resistances': resistances,
        'supports': supports
    }

def get_sma200_status(df_4h):
    """
    Calculates 200 SMA on 4H and determines status.
    Returns a dictionary with status details.
    """
    if len(df_4h) < 205: # Need enough for SMA and slope
        return None
        
    # Calculate SMA200
    df = df_4h.copy()
    df['sma200'] = df['close'].rolling(window=200).mean()
    
    sma200_vals = df['sma200'].values
    current_price = df['close'].iloc[-1]
    prev_price = df['close'].iloc[-2]
    current_sma = sma200_vals[-1]
    
    # 1. Distance and Position
    dist_pct = (current_price - current_sma) / current_sma * 100
    position = "ABOVE" if current_price > current_sma else "BELOW"
    
    # 2. Status States
    status = "Normal distance"
    
    # Approaching (within 1.5%)
    if abs(dist_pct) <= 1.5:
        status = "Approaching"
        
    # Bouncing (within 0.5% last candle, now moving away)
    prev_dist_pct = (prev_price - sma200_vals[-2]) / sma200_vals[-2] * 100
    if abs(prev_dist_pct) <= 0.5:
        # Moving away check
        if position == "ABOVE" and current_price > prev_price:
            status = "Bouncing"
        elif position == "BELOW" and current_price < prev_price:
            status = "Bouncing"
            
    # Breaking (crossed in last 3 candles)
    crossed = False
    for i in range(-3, 0):
        prev_p = df['close'].iloc[i-1]
        curr_p = df['close'].iloc[i]
        prev_s = sma200_vals[i-1]
        curr_s = sma200_vals[i]
        if (prev_p < prev_s and curr_p > curr_s) or (prev_p > prev_s and curr_p < curr_s):
            crossed = True
            break
    if crossed:
        status = "Breaking"
        
    # 3. Slope (last 5 candles)
    slope = sma200_vals[-1] - sma200_vals[-5]
    threshold = current_sma * 0.00001 # Small threshold for "Flat"
    
    if slope > threshold:
        slope_status = "Rising ✅"
    elif slope < -threshold:
        slope_status = "Falling 🔴"
    else:
        slope_status = "Flat ➡️"
        
    return {
        'value': current_sma,
        'position': position,
        'dist_pct': dist_pct,
        'status': status,
        'slope': slope,
        'slope_status': slope_status
    }
