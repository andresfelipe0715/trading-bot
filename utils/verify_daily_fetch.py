from data import fetch_binance_ohlcv

def verify_daily_fetch():
    print("--- Verifying Daily Candle Fetch (500 candles) ---")
    symbol = "BTCUSDT"
    df_daily = fetch_binance_ohlcv(symbol, "1d", 500)
    
    if df_daily.empty:
        print("  ❌ Failed to fetch daily candles")
        return
        
    count = len(df_daily)
    oldest = df_daily.iloc[0]['timestamp']
    newest = df_daily.iloc[-1]['timestamp']
    
    print(f"  Daily candles loaded: {count}")
    print(f"  Oldest daily candle: {oldest}")
    print(f"  Newest daily candle: {newest}")
    
    expected_days = 500
    if count == expected_days:
        print(f"  ✅ Correctly fetched {expected_days} candles.")
    else:
        print(f"  ⚠️ Fetched {count} candles (expected {expected_days}).")
        
    import datetime
    delta = newest - oldest
    print(f"  History span: {delta.days} days")
    if delta.days >= 490: # Allowing for slight variations
        print("  ✅ History span is sufficient (~1.4 years).")
    else:
        print("  ❌ History span is too short!")

if __name__ == "__main__":
    verify_daily_fetch()
