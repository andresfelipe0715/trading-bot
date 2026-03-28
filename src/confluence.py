def calculate_confluence(tf_data):
    """
    Calculates a confluence score based on signals from 4H, 1H, and 15M timeframes.
    tf_data is a dict: {
        '4h': {'rsi': val, 'macd_hist': val, 'signals': [...]},
        '1h': {'rsi': val, 'macd_status': str, 'signals': [...]},
        '15m': {'rsi': val, 'signals': [...]}
    }
    """
    score = 0
    reasons = []

    # 1. 4H LOGIC - BIAS LAYER (Weight: 2-3)
    data_4h = tf_data['4h']
    # RSI OB/OS
    if data_4h['rsi'] > 70:
        score -= 3
        reasons.append("4H RSI overbought (-3)")
    elif data_4h['rsi'] < 30:
        score += 3
        reasons.append("4H RSI oversold (+3)")
    
    # 4H Divergences
    for s in data_4h['signals']:
        if "Bullish" in s['type']:
            val = 3 if "Classic" in s['type'] else 2
            score += val
            reasons.append(f"4H {s['type']} ({s['indicator']}) (+{val})")
        elif "Bearish" in s['type']:
            val = 3 if "Classic" in s['type'] else 2
            score -= val
            reasons.append(f"4H {s['type']} ({s['indicator']}) (-{val})")

    # 4H MACD Momentum
    macd_4h = data_4h.get('macd_status', "")
    if "Strong Bullish" in macd_4h:
        score += 1.5
        reasons.append(f"4H {macd_4h} (+1.5)")
    elif "Strong Bearish" in macd_4h:
        score -= 1.5
        reasons.append(f"4H {macd_4h} (-1.5)")
    elif "Exhaustive" in macd_4h:
        val = 0.5 if "Bullish" in macd_4h else -0.5
        score += val
        reasons.append(f"4H {macd_4h} ({val:+.1f})")
    elif "Imminent" in macd_4h:
        val = 0.5 if "Bullish" in macd_4h else -0.5
        score += val
        reasons.append(f"4H {macd_4h} ({val:+.1f})")

    # 2. 1H LOGIC - CONFIRMATION LAYER (Weight: 1-2)
    data_1h = tf_data['1h']
    bias = 1 if score > 0 else -1 if score < 0 else 0
    
    for s in data_1h['signals']:
        direction = 1 if "Bullish" in s['type'] else -1
        if direction == bias and bias != 0:
            score += direction * 2
            reasons.append(f"1H {s['type']} confirmation (+{direction * 2})")
        elif direction != bias and bias != 0:
            score += direction * 1
            reasons.append(f"1H {s['type']} conflict ({direction * 1})")

    # 1H MACD Status
    macd_1h = data_1h.get('macd_status', "")
    if "Strong" in macd_1h or "Exhaustive" in macd_1h:
        direction = 1 if "Bullish" in macd_1h else -1
        val = 1.5 if "Strong" in macd_1h else 0.5
        score += direction * val
        reasons.append(f"1H {macd_1h} ({direction * val:+.1f})")
    elif "Imminent" in macd_1h:
        direction = 1 if "Bullish" in macd_1h else -1
        score += direction * 0.5
        reasons.append(f"1H {macd_1h} ({direction * 0.5:+.1f})")

    # 3. 15M LOGIC - ENTRY TRIGGER LAYER (Weight: 1-3)
    data_15m = tf_data.get('15m', {})
    for s in data_15m.get('signals', []):
        direction = 1 if "Bullish" in s['type'] else -1
        if direction == bias and bias != 0:
            val = 3 if s.get('size') == "BIG" else 1
            score += direction * val
            reasons.append(f"15M {s['size']} {s['type']} trigger (+{direction * val})")
        elif direction != bias and bias != 0:
            # Hard contradiction veto is handled in decision making, but we subtract score
            score += direction * 2
            reasons.append(f"15M {s['type']} veto potential ({direction * 2})")

    # 4. MARKET STRUCTURE ADJUSTMENTS
    # Store base score before structure for gate logic
    base_score = score
    structure_data = tf_data.get('market_structure', {})
    
    if structure_data:
        adj_score, adj_reasons = calculate_market_structure_adjustments(base_score, structure_data)
        score += adj_score
        reasons.extend(adj_reasons)

    return score, reasons, base_score

def calculate_market_structure_adjustments(base_score, structure):
    """
    Applies market structure rules (S/R, 200 SMA) to the confluence score.
    Includes the 'Base Score Gate' logic.
    """
    adj = 0
    adj_reasons = []
    
    # Base Score Gate: 
    # If base score is between -3 and +3, cap ALL market structure adjustments at ±1 total.
    is_weak_signal = abs(base_score) < 4
    
    # 1. 200 SMA Rules
    sma = structure.get('sma200')
    if sma:
        # Macro alignment
        if sma['position'] == "ABOVE" and base_score > 0:
            adj += 1
            adj_reasons.append("Price above 200 SMA + bullish (+1)")
        elif sma['position'] == "ABOVE" and base_score < 0:
            adj += 1
            adj_reasons.append("Price above 200 SMA + bearish (+1 reduces)")
        elif sma['position'] == "BELOW" and base_score < 0:
            adj -= 1
            adj_reasons.append("Price below 200 SMA + bearish (-1)")
        elif sma['position'] == "BELOW" and base_score > 0:
            adj -= 1
            adj_reasons.append("Price below 200 SMA + bullish (-1 reduces)")
            
        # Slope alignment (±0.5)
        if sma['slope_status'] == "Rising ✅" and base_score > 0:
            adj += 0.5
            adj_reasons.append("200 SMA rising + bullish (+0.5)")
        elif sma['slope_status'] == "Falling 🔴" and base_score < 0:
            adj -= 0.5
            adj_reasons.append("200 SMA falling + bearish (-0.5)")
            
        # Specific States (Approaching, Bouncing, Breaking)
        if sma['status'] == "Approaching":
            val = 1 if base_score > 0 else -1
            adj += val
            adj_reasons.append(f"Price approaching 200 SMA ({val:+.1f})")
        elif sma['status'] == "Bouncing":
            val = 1.5 if base_score > 0 else -1.5
            adj += val
            adj_reasons.append(f"Price bouncing off 200 SMA ({val:+.1f})")
        elif sma['status'] == "Breaking":
            val = 2 if base_score > 0 else -2
            adj += val
            adj_reasons.append(f"Price breaking 200 SMA ({val:+.1f})")

    # 2. S/R Level Rules (4H and Daily)
    all_levels = structure.get('4h_levels', {}).get('resistances', []) + \
                 structure.get('4h_levels', {}).get('supports', []) + \
                 structure.get('daily_levels', {}).get('resistances', []) + \
                 structure.get('daily_levels', {}).get('supports', [])
                 
    for level in all_levels:
        is_daily = level.get('label') == "MAJOR"
        is_merged = level.get('merged', False)
        dist = level['dist_pct']
        strength = level['strength']
        l_price = level['price']
        
        # 4H Rules (1.5% range)
        if not is_daily and dist <= 1.5:
            # Resistance
            if any(l['price'] == l_price for l in structure['4h_levels']['resistances']):
                if base_score < 0:
                    val = -1 if strength == "WEAK" else -2 if strength == "MEDIUM" else -3
                    adj += val
                    adj_reasons.append(f"4H {strength} resistance nearby + bearish ({val})")
                elif base_score > 0:
                    adj -= 1
                    adj_reasons.append("4H resistance nearby + bullish (-1 caution)")
            # Support
            elif any(l['price'] == l_price for l in structure['4h_levels']['supports']):
                if base_score > 0:
                    val = 1 if strength == "WEAK" else 2 if strength == "MEDIUM" else 3
                    adj += val
                    adj_reasons.append(f"4H {strength} support nearby + bullish (+{val})")
                elif base_score < 0:
                    adj += 1
                    adj_reasons.append("4H support nearby + bearish (+1 caution)")
            
            # Critical zone (0.3%)
            if dist <= 0.3:
                val = 1 if base_score > 0 else -1
                adj += val
                adj_reasons.append(f"Critical S/R zone (0.3%) ({val:+.1f})")

        # Daily Rules (2% range)
        if is_daily and dist <= 2.0:
            # Merged Level Rule
            if is_merged:
                val = 4 if base_score > 0 else -4
                adj += val
                adj_reasons.append(f"MAJOR + CONFIRMED level nearby ({val:+.1f})")
            else:
                # Resistance
                if any(l['price'] == l_price for l in structure['daily_levels']['resistances']):
                    if base_score < 0:
                        val = -1.5 if strength == "WEAK" else -2.5 if strength == "MEDIUM" else -3.5
                        adj += val
                        adj_reasons.append(f"Daily {strength} resistance nearby + bearish ({val})")
                    else:
                        adj -= 1
                        adj_reasons.append("Daily resistance opposing score (-1)")
                # Support
                elif any(l['price'] == l_price for l in structure['daily_levels']['supports']):
                    if base_score > 0:
                        val = 1.5 if strength == "WEAK" else 2.5 if strength == "MEDIUM" else 3.5
                        adj += val
                        adj_reasons.append(f"Daily {strength} support nearby + bullish (+{val})")
                    else:
                        adj += 1
                        adj_reasons.append("Daily support opposing score (+1)")

    # Apply Base Score Gate
    if is_weak_signal:
        if abs(adj) > 1.0:
            # Keep original sign but cap at 1
            original_adj = adj
            adj = 1.0 if adj > 0 else -1.0
            adj_reasons.append(f"⚠️ Market structure capped at ±1 (Base signal {base_score} is weak, original adj was {original_adj:+.1f})")

    return adj, adj_reasons

def get_decision(score):
    if score >= 5: return "LONG"
    if score <= -5: return "SHORT"
    if score >= 3: return "LEAN LONG"
    if score <= -3: return "LEAN SHORT"
    return "WAIT"
