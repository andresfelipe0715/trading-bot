import time
import json
from datetime import datetime
from data import fetch_binance_ohlcv
from indicators import calculate_indicators
from macd_divergence import detect_macd_divergence
from rsi_divergence import detect_rsi_divergence
from confluence import calculate_confluence, get_decision
from market_structure import get_sr_levels, get_sma200_status
#from gemini import analyze_signals
from ollama_ai import analyze_signals_ollama as analyze_signals
from trade_manager import (
    calculate_trade_levels, calculate_rr, save_active_trade, 
    load_active_trade, clear_active_trade, log_signal, log_trade_completion
)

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
        with open("state.json", "w") as f:
            json.dump(clean_data, f, indent=4)
    except Exception as e:
        print(f"  ⚠️ Error saving state: {e}")

def run_bot():
    print("🚀 Starting Multi-Timeframe Trading Bot with Memory...")
    
    # Memory layer
    prev_cycle = None
    
    # Configuration
    symbol = "BTCUSDT"
    backtest_mode = False # Set to True to auto-take all signals
    while True:
        try:
            now_dt = datetime.now()
            now = now_dt.strftime("%Y-%m-%d %H:%M:%S")
            # Calculate next refresh (now + 15 minutes)
            from datetime import timedelta
            next_refresh = (now_dt + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
            
            print(f"\n============================================================")
            print(f"🕐 NEW ANALYSIS CYCLE — [{now}]")
            print(f"============================================================")
            
            # 📊 FETCHING DATA...
            print("\n📊 FETCHING DATA...")
            df_4h = fetch_binance_ohlcv(symbol, "4h", 500)
            if df_4h.empty:
                print("  ❌ 4H candles failed to load!")
            else:
                print("  ✅ 4H candles loaded")

            df_1h = fetch_binance_ohlcv(symbol, "1h", 500)
            if df_1h.empty:
                print("  ❌ 1H candles failed to load!")
            else:
                print("  ✅ 1H candles loaded")

            df_15m = fetch_binance_ohlcv(symbol, "15m", 500)
            if df_15m.empty:
                print("  ❌ 15M candles failed to load!")
            else:
                print("  ✅ 15M candles loaded")

            df_daily = fetch_binance_ohlcv(symbol, "1d", 500)
            if df_daily.empty:
                print("  ❌ Daily candles failed to load!")
            else:
                print("  ✅ Daily candles loaded")

            if df_4h.empty or df_1h.empty or df_15m.empty or df_daily.empty:
                print("\n⚠️ Skipping analysis cycle due to missing data. Retrying in 60s...")
                time.sleep(60)
                continue
            
            current_price = df_15m['close'].iloc[-1]
            
            # --- 🛡️ TRADE MONITORING ---
            active_trade = load_active_trade()
            if active_trade and active_trade.get('active'):
                print(f"\n🛡️ MONITORING ACTIVE {active_trade['direction']} TRADE")
                pnl_usd = current_price - active_trade['entry_price'] if active_trade['direction'] == "LONG" else active_trade['entry_price'] - current_price
                pnl_pct = (pnl_usd / active_trade['entry_price']) * 100
                print(f"  Entry: ${active_trade['entry_price']:,} | Current: ${current_price:,}")
                print(f"  P&L: ${pnl_usd:,.2f} ({pnl_pct:+.2f}%)")
                
                # Check SL
                is_sl_hit = (active_trade['direction'] == "LONG" and current_price <= active_trade['stop_loss']) or \
                            (active_trade['direction'] == "SHORT" and current_price >= active_trade['stop_loss'])
                
                # Check TP1
                is_tp1_hit = not active_trade.get('tp1_hit') and (
                    (active_trade['direction'] == "LONG" and current_price >= active_trade['tp1']) or
                    (active_trade['direction'] == "SHORT" and current_price <= active_trade['tp1'])
                )
                
                # Check TP2
                is_tp2_hit = active_trade.get('tp1') and not active_trade.get('tp2_hit') and (
                    (active_trade['direction'] == "LONG" and current_price >= active_trade.get('tp2', float('inf'))) or
                    (active_trade['direction'] == "SHORT" and current_price <= active_trade.get('tp2', 0))
                )
                
                if is_sl_hit:
                    print(f"  🔴 STOP LOSS HIT at ${current_price:,}!")
                    log_trade_completion(active_trade, current_price, "STOP_LOSS")
                    clear_active_trade()
                    active_trade = None
                elif is_tp2_hit:
                    print(f"  🔥 TP2 HIT at ${current_price:,}! FULL WIN.")
                    log_trade_completion(active_trade, current_price, "TP2_HIT")
                    clear_active_trade()
                    active_trade = None
                elif is_tp1_hit:
                    print(f"  ✅ TP1 HIT at ${current_price:,}! Moving SL to breakeven.")
                    active_trade['tp1_hit'] = True
                    active_trade['stop_loss'] = active_trade['entry_price'] # Breakeven
                    save_active_trade(active_trade)
                else:
                    print("  ⏳ No exits hit. Holding position...")
            
            # --- MARKET STRUCTURE ---
            print("\n📍 DETECTING MARKET STRUCTURE...")
            levels_4h = get_sr_levels(df_4h, "4H")
            levels_daily = get_sr_levels(df_daily, "Daily")
            sma200_data = get_sma200_status(df_4h)
            
            # Merge logic: If a Daily level and a 4H level are within 0.5% of each other, merge them
            for d_l in levels_daily['resistances'] + levels_daily['supports']:
                for h_l in levels_4h['resistances'] + levels_4h['supports']:
                    diff_pct = abs(d_l['price'] - h_l['price']) / ((d_l['price'] + h_l['price']) / 2) * 100
                    if diff_pct <= 0.5:
                        d_l['merged'] = True
                        h_l['merged'] = True
                        d_l['strength'] = "MAJOR + CONFIRMED"
            
            market_structure = {
                '4h_levels': levels_4h,
                'daily_levels': levels_daily,
                'sma200': sma200_data
            }
            
            # Rule 4: Round all prices to 2 decimal places for AI
            def round_prices(obj):
                if isinstance(obj, dict):
                    return {k: round_prices(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [round_prices(i) for i in obj]
                elif isinstance(obj, float):
                    return round(obj, 2)
                return obj
            market_structure = round_prices(market_structure)
            
            # Previous Cycle Check
            if prev_cycle:
                move_usd = current_price - prev_cycle['price']
                move_pct = (move_usd / prev_cycle['price']) * 100
                
                # Determine color and favor
                color_emoji = "🟢" if prev_cycle['decision'] in ["LONG", "LEAN LONG"] else "🔴" if prev_cycle['decision'] in ["SHORT", "LEAN SHORT"] else "⚪"
                in_favor = "✅ in favor" if (prev_cycle['decision'] in ["LONG", "LEAN LONG"] and move_usd > 0) or \
                                          (prev_cycle['decision'] in ["SHORT", "LEAN SHORT"] and move_usd < 0) else "❌ against"
                if prev_cycle['decision'] == "WAIT": in_favor = "➖"
                
                direction = "up" if move_usd > 0 else "down"
                
                print(f"\n🔁 PREVIOUS CYCLE CHECK")
                print(f"  Last decision: {prev_cycle['decision']} {color_emoji} (score: {prev_cycle['score']}) at ${prev_cycle['price']:,.2f} — 15 mins ago")
                print(f"  Current price: ${current_price:,.2f} — moved ${abs(move_usd):,.2f} {direction} ({move_pct:+.2f}%) {in_favor} of {prev_cycle['decision']}")
                print(f"  Entry condition: \"{prev_cycle['entry']}\"")
                print(f"  Invalidation: \"{prev_cycle['invalidation']}\"")
                
                # Add price change to prev_cycle context for Gemini
                prev_cycle['price_change'] = move_pct

            # 2. Indicators & Signals
            df_4h = calculate_indicators(df_4h)
            df_1h = calculate_indicators(df_1h)
            df_15m = calculate_indicators(df_15m)
            
            raw_signals_4h = detect_macd_divergence(df_4h) + detect_rsi_divergence(df_4h)
            raw_signals_1h = detect_macd_divergence(df_1h) + detect_rsi_divergence(df_1h)
            raw_signals_15m = detect_macd_divergence(df_15m) + detect_rsi_divergence(df_15m)
            
            signals_4h, report_4h = filter_signals(raw_signals_4h, len(df_4h)-1, "4H")
            signals_1h, report_1h = filter_signals(raw_signals_1h, len(df_1h)-1, "1H")
            signals_15m, report_15m = filter_signals(raw_signals_15m, len(df_15m)-1, "15M")

            macd_status_4h = get_macd_status(df_4h)
            macd_status_1h = get_macd_status(df_1h)
            
            print("\n📈 INDICATORS CALCULATED")
            rsi_4h = df_4h['rsi'].iloc[-1]
            status_4h = "OVERBOUGHT 🔴" if rsi_4h > 70 else "OVERSOLD 🟢" if rsi_4h < 30 else "NEUTRAL"
            print(f"  4H  → RSI: {rsi_4h:.1f} ({status_4h}) | MACD Hist: {df_4h['macd_hist'].iloc[-1]:.2f} ({macd_status_4h})")
            print(f"  1H  → RSI: {df_1h['rsi'].iloc[-1]:.1f} | MACD: {macd_status_1h}")
            
            trigger_15m = ""
            for s in signals_15m: 
                if s.get('size') == "BIG":
                    trigger_15m = f" | BIG {s['type']} detected 🚨"
                    break
            print(f"  15M → RSI: {df_15m['rsi'].iloc[-1]:.1f}{trigger_15m}")

            # 3. Confluence
            tf_data = {
                '4h': {'rsi': rsi_4h, 'macd_status': macd_status_4h, 'signals': signals_4h},
                '1h': {'rsi': df_1h['rsi'].iloc[-1], 'macd_status': macd_status_1h, 'signals': signals_1h},
                '15m': {'rsi': df_15m['rsi'].iloc[-1], 'signals': signals_15m},
                'market_structure': market_structure
            }
            score, reasons, base_score = calculate_confluence(tf_data)
            
            # --- MARKET STRUCTURE OUTPUT ---
            print("\n📍 MARKET STRUCTURE")
            print("─────────────────────────────────────────")
            if sma200_data:
                context = "bullish" if sma200_data['position'] == "ABOVE" else "bearish"
                print(f"  200 SMA (4H): ${sma200_data['value']:,.2f} | Slope: {sma200_data['slope_status']}")
                print(f"  Price vs 200 SMA: {abs(sma200_data['dist_pct']):.1f}% {sma200_data['position']} — macro {context} context")
                print(f"  200 SMA Status: {sma200_data['status']}")
            
            print("\n  MAJOR Levels (Daily):")
            for i, l in enumerate(levels_daily['resistances'], 1):
                warn = " ⚠️ CLOSE" if l['dist_pct'] <= 2.0 else ""
                print(f"    R{i}: ${l['price']:,.2f} — {l['strength']} ({l['count']} touches) — {l['dist_pct']:.1f}% away{warn}")
            for i, l in enumerate(levels_daily['supports'], 1):
                warn = " ⚠️ MAJOR" if l['dist_pct'] <= 2.0 else ""
                print(f"    S{i}: ${l['price']:,.2f} — {l['strength']} ({l['count']} touches) — {l['dist_pct']:.1f}% away{warn}")

            print("\n  4H Levels:")
            for i, l in enumerate(levels_4h['resistances'], 1):
                warn = " ⚠️ CLOSE" if l['dist_pct'] <= 1.5 else ""
                print(f"    R{i}: ${l['price']:,.2f} — {l['strength']} ({l['count']} touches) — {l['dist_pct']:.1f}% away{warn}")
            for i, l in enumerate(levels_4h['supports'], 1):
                warn = " ⚠️ CLOSE" if l['dist_pct'] <= 1.5 else ""
                print(f"    S{i}: ${l['price']:,.2f} — {l['strength']} ({l['count']} touches) — {l['dist_pct']:.1f}% away{warn}")

            print("\n  ⚡ SCORE ADJUSTMENTS FROM STRUCTURE:")
            print(f"    Base score before structure: {base_score}")
            gate_status = "full weight applied ✅" if abs(base_score) >= 4 else "capped at ±1 ⚠️"
            print(f"    Base score {'signal' if abs(base_score) >= 4 else 'weak'} → {gate_status}")
            
            # Extract and print structure reasons
            for r in reasons:
                if any(kw in r for kw in ["SMA", "level", "resistance", "support", "S/R", "capped"]):
                    print(f"    {r}")
            
            # Print Final Adjustments
            from confluence import calculate_market_structure_adjustments
            final_adj, _ = calculate_market_structure_adjustments(base_score, market_structure)
            print(f"    Final structure adjustment: {final_adj:+.1f}")
            print(f"    Score after structure: {score}")

            print("\n🔍 DIVERGENCES DETECTED")
            if not (report_4h or report_1h or report_15m): print("  None active within window")
            for r in report_4h: print(f"  {r}")
            for r in report_1h: print(f"  {r}")
            for r in report_15m: print(f"  {r}")

            decision_text = get_decision(score)
            score_color = "🟢" if score > 0 else "🔴" if score < 0 else "⚪"
            print(f"\n📊 CONFLUENCE SCORE: {score} → {decision_text} {score_color}")
            if reasons: print(f"  Signals: {', '.join(reasons)}")

            # --- 🚧 TRADE BLOCKING & SIGNAL LOGGING ---
            sl, tp1, tp2 = None, None, None
            rr_tp1, rr_tp2 = 0, 0
            user_action = "PENDING"
            
            # Auto-calculate levels for strong signals
            if abs(score) >= 5:
                direction = "LONG" if score > 0 else "SHORT"
                sl, tp1, tp2 = calculate_trade_levels(direction, current_price, tf_data['market_structure'])
                rr_tp1 = calculate_rr(current_price, sl, tp1)
                rr_tp2 = calculate_rr(current_price, sl, tp2) if tp2 else 0
                
            # Manage Active Trade Blocking
            if active_trade and active_trade.get('active'):
                # Exception: Imminent Signal same direction
                if abs(score) >= 8 and ((score > 0 and active_trade['direction'] == "LONG") or (score < 0 and active_trade['direction'] == "SHORT")):
                    print(f"\n⚡ IMMINENT SIGNAL DETECTED (score {score}) — aligns with active {active_trade['direction']}")
                    print("   This reinforces your current position. No new trade needed.")
                    user_action = "BLOCKED_REINFORCED"
                else:
                    print(f"\n🔒 ACTIVE TRADE IN PROGRESS — SKIPPING NEW SIGNAL ({decision_text})")
                    user_action = "BLOCKED"
                    # Skip AI and further analysis
                    print("\n⏳ Next cycle in 15 minutes...")
                    time.sleep(900)
                    continue

            # 4. AI Analysis
            tf_summary = f"4H: RSI {rsi_4h:.1f}, Hist {macd_status_4h}, Signals: {signals_4h}\n"
            tf_summary += f"1H: RSI {df_1h['rsi'].iloc[-1]:.1f}, MACD {macd_status_1h}, Signals: {signals_1h}\n"
            tf_summary += f"15M: RSI {df_15m['rsi'].iloc[-1]:.1f}, Signals: {signals_15m}\n"
            tf_summary += f"MARKET STRUCTURE: {json.dumps(market_structure)}"
            
            print("\n🤖 GEMINI DECISION")
            print("══════════════════════════════")
            analysis = analyze_signals(tf_summary, score, reasons, prev_cycle)
            print(analysis)
            print("══════════════════════════════")
            
            # Save for next cycle
            current_decision, current_entry, current_invalidation = parse_ai_response(analysis)
            
            # --- 🧪 BACKTEST MODE AUTO-EXECUTION ---
            if backtest_mode and abs(score) >= 5 and not (active_trade and active_trade.get('active')):
                print(f"\n🧪 BACKTEST MODE: Auto-taking {current_decision} setup...")
                direction = "LONG" if score > 0 else "SHORT"
                trade_data = {
                    "active": True,
                    "direction": direction,
                    "entry_price": current_price,
                    "stop_loss": sl,
                    "tp1": tp1,
                    "tp2": tp2,
                    "tp1_hit": False,
                    "tp2_hit": False,
                    "entry_time": now,
                    "confluence_score": score,
                    "signal_reasons": reasons,
                    "status": "OPEN"
                }
                save_active_trade(trade_data)
                user_action = "AUTO_TAKEN"
                active_trade = trade_data
            
            # Prepare state for frontend
            full_state = {
                'now': now,
                'next_refresh': next_refresh,
                'price': current_price,
                'decision': current_decision,
                'score': score,
                'reasons': reasons,
                'analysis': analysis,
                'entry': current_entry,
                'invalidation': current_invalidation,
                'trade_setup': {
                    'sl': sl,
                    'tp1': tp1,
                    'tp2': tp2,
                    'rr_tp1': rr_tp1,
                    'rr_tp2': rr_tp2,
                    'risk_pct': abs(sl - current_price) / current_price * 100 if sl else 0
                } if abs(score) >= 5 else None,
                'active_trade': active_trade,
                'indicators': {
                    '4h': {
                        'rsi': float(rsi_4h), 
                        'macd_hist': float(df_4h['macd_hist'].iloc[-1]),
                        'macd_status': macd_status_4h
                    },
                    '1h': {
                        'rsi': float(df_1h['rsi'].iloc[-1]), 
                        'macd_hist': float(df_1h['macd_hist'].iloc[-1]),
                        'macd_status': macd_status_1h
                    },
                    '15m': {'rsi': float(df_15m['rsi'].iloc[-1])}
                },
                'signals': {
                    '4h': signals_4h,
                    '1h': signals_1h,
                    '15m': signals_15m
                },
                'market_structure': market_structure,
                'prev_cycle': prev_cycle
            }
            save_state(full_state)

            # Log signal
            log_data = {
                'direction': "LONG" if score > 0 else "SHORT" if score < 0 else "WAIT",
                'score': score,
                'decision': current_decision,
                'entry': current_price,
                'sl': sl,
                'tp1': tp1,
                'tp2': tp2,
                'rr_tp1': rr_tp1,
                'rr_tp2': rr_tp2,
                'user_action': user_action,
                'reasons': reasons,
                'structure_notes': f"SMA 200 {sma200_data['position']} at {sma200_data['value']}"
            }
            log_signal(log_data)

            prev_cycle = {
                'decision': current_decision,
                'score': score,
                'entry': current_entry,
                'invalidation': current_invalidation,
                'price': current_price,
                'timestamp': now
            }
            
            print("\n⏳ Next cycle in 15 minutes...")
            time.sleep(900)
            
        except KeyboardInterrupt:
            print("\n👋 Bot stopped by user.")
            break
        except Exception as e:
            print(f"⚠️ An error occurred: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(60)

if __name__ == "__main__":
    run_bot()
