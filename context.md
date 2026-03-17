
 BTC Trading Bot — No Auth Required
🧱 Stack Overview

Data: Binance Public REST API (no keys needed)
Indicators: RSI + MACD (calculated locally)
Analysis: Your divergence algorithm
AI Layer: Gemini 2.5 Flash (agentic reasoning)
Output: Buy/Short signal + explanation


🐍 Full Python Translation
indicators.py
pythonimport ta
import numpy as np
import pandas as pd

def add_indicators(df, fast=12, slow=26, signal=9, rsi_period=14):
    df = df.copy()
    df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=rsi_period).rsi()
    macd_obj = ta.trend.MACD(df['close'], window_fast=fast,
                              window_slow=slow, window_sign=signal)
    df['macd']        = macd_obj.macd()
    df['macd_signal'] = macd_obj.macd_signal()
    df['macd_hist']   = macd_obj.macd_diff()
    return df

macd_divergence.py — Exact translation of your PineScript
pythonimport numpy as np

def detect_macd_divergences(df):
    """
    Translates your PineScript MACD divergence indicator exactly.
    Walks histogram phases (negative/positive blocks) to find:
    - Classic Bullish  : price no lower low, histogram lower low  → LONG
    - Hidden Bullish   : price lower low,    histogram no lower low → LONG (trend continuation)
    - Classic Bearish  : price higher high,  histogram no higher high → SHORT
    - Hidden Bearish   : price no higher high, histogram higher high  → SHORT (trend continuation)
    """
    signals = []
    hist  = df['macd_hist'].values
    lows  = df['low'].values
    highs = df['high'].values
    n     = len(hist)

    # ── BULLISH (mirrors your bullish() function) ──────────────────────────
    # Trigger: histogram crosses from negative to zero/positive
    for i in range(1, n - 1):
        crossed_up = hist[i - 1] < 0 and hist[i] >= 0

        if not crossed_up:
            continue

        # Walk back through nearest negative phase
        price_nearest = np.inf
        macd_nearest  = np.inf
        j = i - 1
        while j >= 0 and hist[j] < 0:
            if lows[j]  < price_nearest: price_nearest = lows[j]
            if hist[j]  < macd_nearest:  macd_nearest  = hist[j]
            j -= 1

        # Skip the positive phase in between
        while j >= 0 and hist[j] >= 0:
            j -= 1

        # Walk back through furthest negative phase
        price_furthest = np.inf
        macd_furthest  = np.inf
        while j >= 0 and hist[j] < 0:
            if lows[j]  < price_furthest: price_furthest = lows[j]
            if hist[j]  < macd_furthest:  macd_furthest  = hist[j]
            j -= 1

        if price_furthest == np.inf:
            continue  # No second phase found

        # Classic Bullish: price NOT lower low, histogram IS lower low
        if not (price_nearest < price_furthest) and (macd_nearest < macd_furthest):
            signals.append({
                "bar": i, "type": "LONG",
                "divergence": "classic",
                "indicator": "MACD",
                "reason": "📈 Classic Bullish MACD — Histogram made lower low, price held higher low"
            })

        # Hidden Bullish: price IS lower low, histogram NOT lower low
        if (price_nearest < price_furthest) and not (macd_nearest < macd_furthest):
            signals.append({
                "bar": i, "type": "LONG",
                "divergence": "hidden",
                "indicator": "MACD",
                "reason": "📈 Hidden Bullish MACD — Price lower low but histogram higher low (trend continues up)"
            })

    # ── BEARISH (mirrors your bearish() function) ──────────────────────────
    # Trigger: histogram crosses from positive to zero/negative
    for i in range(1, n - 1):
        crossed_down = hist[i - 1] > 0 and hist[i] <= 0

        if not crossed_down:
            continue

        # Walk back through nearest positive phase
        price_nearest = -np.inf
        macd_nearest  = -np.inf
        j = i - 1
        while j >= 0 and hist[j] > 0:
            if highs[j] > price_nearest: price_nearest = highs[j]
            if hist[j]  > macd_nearest:  macd_nearest  = hist[j]
            j -= 1

        # Skip the negative phase in between
        while j >= 0 and hist[j] <= 0:
            j -= 1

        # Walk back through furthest positive phase
        price_furthest = -np.inf
        macd_furthest  = -np.inf
        while j >= 0 and hist[j] > 0:
            if highs[j] > price_furthest: price_furthest = highs[j]
            if hist[j]  > macd_furthest:  macd_furthest  = hist[j]
            j -= 1

        if price_furthest == -np.inf:
            continue  # No second phase found

        # Classic Bearish: price IS higher high, histogram NOT higher high
        if (price_nearest > price_furthest) and not (macd_nearest > macd_furthest):
            signals.append({
                "bar": i, "type": "SHORT",
                "divergence": "classic",
                "indicator": "MACD",
                "reason": "📉 Classic Bearish MACD — Price made higher high, histogram made lower high"
            })

        # Hidden Bearish: price NOT higher high, histogram IS higher high
        if not (price_nearest > price_furthest) and (macd_nearest > macd_furthest):
            signals.append({
                "bar": i, "type": "SHORT",
                "divergence": "hidden",
                "indicator": "MACD",
                "reason": "📉 Hidden Bearish MACD — Histogram higher high but price held lower high (trend continues down)"
            })

    # Return only the most recent signal
    return signals[-1] if signals else None

rsi_divergence.py — Exact translation of your PineScript
pythonimport numpy as np
import pandas as pd

def find_pivot_lows(series, lb_left=5, lb_right=5):
    """Replicates ta.pivotlow() — a confirmed low with lb_left bars before and lb_right after."""
    pivots = [False] * len(series)
    for i in range(lb_left, len(series) - lb_right):
        window = series[i - lb_left: i + lb_right + 1]
        if series[i] == min(window):
            pivots[i] = True
    return pivots

def find_pivot_highs(series, lb_left=5, lb_right=5):
    """Replicates ta.pivothigh()"""
    pivots = [False] * len(series)
    for i in range(lb_left, len(series) - lb_right):
        window = series[i - lb_left: i + lb_right + 1]
        if series[i] == max(window):
            pivots[i] = True
    return pivots

def detect_rsi_divergences(df, lb_left=5, lb_right=5,
                            range_lower=5, range_upper=60):
    """
    Exact translation of your RSI PineScript divergence indicator.
    Uses pivot high/low detection with range window validation.
    Returns the most recent signal found.
    """
    signals = []
    rsi   = df['rsi'].values
    lows  = df['low'].values
    highs = df['high'].values
    n     = len(rsi)

    pl_found = find_pivot_lows(rsi,  lb_left, lb_right)
    ph_found = find_pivot_highs(rsi, lb_left, lb_right)

    def in_range(current_idx, prev_pivot_idx):
        bars = current_idx - prev_pivot_idx
        return range_lower <= bars <= range_upper

    # ── BULLISH pivots ─────────────────────────────────────────────────────
    pivot_low_indices = [i for i in range(n) if pl_found[i]]

    for k in range(1, len(pivot_low_indices)):
        cur  = pivot_low_indices[k]      # current pivot low
        prev = pivot_low_indices[k - 1]  # previous pivot low

        if not in_range(cur, prev):
            continue

        osc_cur  = rsi[cur]
        osc_prev = rsi[prev]
        low_cur  = lows[cur]
        low_prev = lows[prev]

        # Regular Bullish: price lower low + RSI higher low
        if low_cur < low_prev and osc_cur > osc_prev:
            signals.append({
                "bar": cur, "type": "LONG",
                "divergence": "classic",
                "indicator": "RSI",
                "reason": f"📈 Classic Bullish RSI — Price lower low (${low_cur:.0f} < ${low_prev:.0f}), RSI higher low ({osc_cur:.1f} > {osc_prev:.1f})"
            })

        # Hidden Bullish: price higher low + RSI lower low
        if low_cur > low_prev and osc_cur < osc_prev:
            signals.append({
                "bar": cur, "type": "LONG",
                "divergence": "hidden",
                "indicator": "RSI",
                "reason": f"📈 Hidden Bullish RSI — Price higher low (${low_cur:.0f} > ${low_prev:.0f}), RSI lower low ({osc_cur:.1f} < {osc_prev:.1f})"
            })

    # ── BEARISH pivots ─────────────────────────────────────────────────────
    pivot_high_indices = [i for i in range(n) if ph_found[i]]

    for k in range(1, len(pivot_high_indices)):
        cur  = pivot_high_indices[k]
        prev = pivot_high_indices[k - 1]

        if not in_range(cur, prev):
            continue

        osc_cur   = rsi[cur]
        osc_prev  = rsi[prev]
        high_cur  = highs[cur]
        high_prev = highs[prev]

        # Regular Bearish: price higher high + RSI lower high
        if high_cur > high_prev and osc_cur < osc_prev:
            signals.append({
                "bar": cur, "type": "SHORT",
                "divergence": "classic",
                "indicator": "RSI",
                "reason": f"📉 Classic Bearish RSI — Price higher high (${high_cur:.0f} > ${high_prev:.0f}), RSI lower high ({osc_cur:.1f} < {osc_prev:.1f})"
            })

        # Hidden Bearish: price lower high + RSI higher high
        if high_cur < high_prev and osc_cur > osc_prev:
            signals.append({
                "bar": cur, "type": "SHORT",
                "divergence": "hidden",
                "indicator": "RSI",
                "reason": f"📉 Hidden Bearish RSI — Price lower high (${high_cur:.0f} < ${high_prev:.0f}), RSI higher high ({osc_cur:.1f} > {osc_prev:.1f})"
            })

    # Return only the most recent signal
    return signals[-1] if signals else None

gemini.py — Updated with all 4 signal types
pythonimport google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-2.5-flash-preview-04-17")

def ask_gemini(df, rsi_signal, macd_signal):
    latest = df.iloc[-1]

    def fmt(s):
        if s is None: return "None detected"
        return f"[{s['divergence'].upper()} {s['type']}] {s['reason']}"

    prompt = f"""
You are an expert crypto technical analyst specializing in divergence trading.

=== BTC MARKET DATA ===
Price        : ${latest['close']:,.2f}
RSI (14)     : {latest['rsi']:.2f}
MACD         : {latest['macd']:.4f}
MACD Signal  : {latest['macd_signal']:.4f}
MACD Hist    : {latest['macd_hist']:.4f}

=== DETECTED DIVERGENCES ===
RSI  Signal  : {fmt(rsi_signal)}
MACD Signal  : {fmt(macd_signal)}

=== YOUR TASK ===
1. DECISION: LONG / SHORT / WAIT — be direct
2. CONFLUENCE: Do both indicators agree? How strong is the signal?
3. DIVERGENCE TYPE MEANING: Explain what classic vs hidden means here
4. RISK NOTE: What would invalidate this signal?
5. CONFIDENCE: Low / Medium / High — and why

Be concise, professional, like a prop trader briefing a desk.
"""
    response = model.generate_content(prompt)
    return response.text

main.py — Final wired-up bot
pythonimport time
import pandas as pd
import requests
from indicators      import add_indicators
from macd_divergence import detect_macd_divergences
from rsi_divergence  import detect_rsi_divergences
from gemini          import ask_gemini

def get_ohlcv(symbol="BTCUSDT", interval="1h", limit=150):
    url = "https://api.binance.com/api/v3/klines"
    r   = requests.get(url, params={"symbol": symbol,
                                     "interval": interval,
                                     "limit": limit})
    df  = pd.DataFrame(r.json(), columns=[
        'time','open','high','low','close','volume',
        'close_time','qav','trades','tbbav','tbqav','ignore'
    ])
    for col in ['open','high','low','close']:
        df[col] = df[col].astype(float)
    df['time'] = pd.to_datetime(df['time'], unit='ms')
    return df

def run_bot(interval_seconds=3600):
    print("🚀 BTC Divergence Bot — Your Exact Algo (RSI Pivots + MACD Phases)")
    print("=" * 60)

    while True:
        try:
            df           = get_ohlcv(interval="1h", limit=150)
            df           = add_indicators(df)
            rsi_signal   = detect_rsi_divergences(df)
            macd_signal  = detect_macd_divergences(df)
            advice       = ask_gemini(df, rsi_signal, macd_signal)

            print(f"\n⏰  {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"💰  BTC   : ${df['close'].iloc[-1]:,.2f}")
            print(f"📊  RSI   : {df['rsi'].iloc[-1]:.2f}")
            print(f"📈  MACD  : {df['macd_hist'].iloc[-1]:.4f}")
            print(f"\n🔍  RSI  Signal : {rsi_signal['reason']  if rsi_signal  else 'None'}")
            print(f"🔍  MACD Signal : {macd_signal['reason'] if macd_signal else 'None'}")
            print(f"\n🧠  Gemini:\n{advice}")
            print("=" * 60)

        except Exception as e:
            print(f"⚠️  Error: {e}")

        time.sleep(interval_seconds)

if __name__ == "__main__":
    run_bot()
```

---

### 🗂️ Final File Structure
```
btc-bot/
├── .env                  ← GEMINI_API_KEY only
├── main.py               ← Entry point
├── indicators.py         ← RSI + MACD calc
├── macd_divergence.py    ← YOUR exact MACD logic (phase walking)
├── rsi_divergence.py     ← YOUR exact RSI logic (pivot detection)
├── gemini.py             ← Agentic AI layer
└── requirements.txt

⚡ Key Differences From Generic Bot
Generic approachYour exact algoSimple lookback compareMACD walks histogram phasesNo pivot conceptRSI uses ta.pivotlow/high equivalent2 signal types4 types: Classic + Hidden × Bull + BearFixed windowRSI range window (5–60 bars)