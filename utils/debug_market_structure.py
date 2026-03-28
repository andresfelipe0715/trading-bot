import pandas as pd
import numpy as np
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from market_structure import detect_pivots, cluster_levels, get_sr_levels, get_sma200_status
from confluence import calculate_confluence

def test_market_structure():
    print("--- Testing Market Structure Detection ---")
    # Create dummy data with obvious pivots
    data = {
        'high': [100, 101, 105, 101, 100, 95, 96, 110, 96, 95] * 50,
        'low': [90, 91, 95, 91, 90, 85, 86, 100, 86, 85] * 50,
        'close': [95, 96, 100, 96, 95, 90, 91, 105, 91, 90] * 50
    }
    df = pd.DataFrame(data)
    
    p_highs, p_lows = detect_pivots(df)
    print(f"Detected {len(p_highs)} pivot highs and {len(p_lows)} pivot lows.")
    
    levels = cluster_levels(p_highs + p_lows)
    print(f"Significant levels found: {len(levels)}")
    for l in levels:
        print(f"  Level: ${l['price']:.2f} | Count: {l['count']} | Strength: {l['strength']}")

    sr = get_sr_levels(df, "4H")
    print(f"4H Supports: {len(sr['supports'])} | Resistances: {len(sr['resistances'])}")

    # Test SMA200 (need 200+ rows)
    sma_status = get_sma200_status(df)
    if sma_status:
        print(f"SMA200: ${sma_status['value']:.2f} | Position: {sma_status['position']} | Status: {sma_status['status']}")
    else:
        print("Not enough data for SMA200")

def test_confluence_gate():
    print("\n--- Testing Confluence Base Score Gate ---")
    
    # Mock structure data
    structure = {
        '4h_levels': {
            'resistances': [{'price': 10500, 'strength': 'STRONG', 'dist_pct': 0.1}],
            'supports': []
        },
        'daily_levels': {'resistances': [], 'supports': []},
        'sma200': {'position': 'ABOVE', 'slope_status': 'Rising ✅', 'status': 'Normal distance'}
    }
    
    # 1. Weak signal (score 2) - should be capped
    tf_data_weak = {
        '4h': {'rsi': 50, 'signals': []},
        '1h': {'rsi': 50, 'signals': []},
        '15m': {'rsi': 50, 'signals': []},
        'market_structure': structure
    }
    # Manually force some score
    score, reasons, base = calculate_confluence(tf_data_weak)
    print(f"Weak Signal: Base={base} | Final={score}")
    print(f"Reasons: {reasons[-1]}") # Should show capped message
    
    # 2. Strong signal (score 5) - should apply full weight
    tf_data_strong = {
        '4h': {'rsi': 80, 'signals': []}, # -3 from RSI
        '1h': {'rsi': 75, 'signals': [{'type': 'Bearish', 'indicator': 'RSI'}]}, # -1 from conflict/confirm (depending on bias)
        '15m': {'rsi': 75, 'signals': []},
        'market_structure': structure
    }
    score_s, reasons_s, base_s = calculate_confluence(tf_data_strong)
    print(f"Strong Signal: Base={base_s} | Final={score_s}")

def test_level_merging():
    print("\n--- Testing Daily + 4H Level Merging ---")
    
    # 1. Manually set levels - one Daily at $85,000 and one 4H at $85,200 (within 0.5%)
    d_levels = {'resistances': [{'price': 85000, 'label': 'MAJOR', 'strength': 'STRONG', 'count': 5}], 'supports': []}
    h_levels = {'resistances': [{'price': 85200, 'label': 'NORMAL', 'strength': 'MEDIUM', 'count': 3}], 'supports': []}
    
    # 2. Apply merge logic (replicated from main.py)
    for d_l in d_levels['resistances'] + d_levels['supports']:
        for h_l in h_levels['resistances'] + h_levels['supports']:
            diff_pct = abs(d_l['price'] - h_l['price']) / ((d_l['price'] + h_l['price']) / 2) * 100
            if diff_pct <= 0.5:
                d_l['merged'] = True
                h_l['merged'] = True
                d_l['strength'] = "MAJOR + CONFIRMED"
                print(f"  ✅ Merged {d_l['price']} and {h_l['price']} (diff {diff_pct:.3f}%)")
    
    # 3. Test scoring
    # Price at 84800 (within distance for both)
    # Resistance is nearby, signal is bearish (strong signal)
    current_price = 84800
    for l in d_levels['resistances'] + h_levels['resistances']:
        l['dist_pct'] = abs(l['price'] - current_price) / current_price * 100
        
    structure = {
        'daily_levels': d_levels,
        '4h_levels': h_levels,
        'sma200': None
    }
    
    # Strong bearish bias
    tf_data = {
        '4h': {'rsi': 80, 'signals': []}, # -3
        '1h': {'rsi': 80, 'signals': []}, # -1 (confirm)
        '15m': {'rsi': 80, 'signals': []},
        'market_structure': structure
    }
    
    score, reasons, base = calculate_confluence(tf_data)
    print(f"  Base Score: {base}")
    print(f"  Final Score: {score}")
    
    # Expected: base is -4. Adjustment for MAJOR + CONFIRMED distance ~0.3% is -4. 
    # Total should be -8.
    if score == -8:
        print("  ✅ Confluence correctly applied ±4 for merged level.")
    else:
        print(f"  ❌ Expected score -8, got {score}")
        
    # Check for double counting
    major_reasons = [r for r in reasons if "MAJOR + CONFIRMED" in r]
    print(f"  Reasons: {reasons[-1]}")
    if len(major_reasons) == 1:
        print("  ✅ No double counting detected.")
    else:
        print(f"  ❌ Double counting detected! Found {len(major_reasons)} entries.")

if __name__ == "__main__":
    test_market_structure()
    test_confluence_gate()
    test_level_merging()
