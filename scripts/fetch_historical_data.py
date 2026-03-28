import requests
import pandas as pd
import time
from datetime import datetime
import os

def fetch_history(symbol="BTCUSDT", interval="15m", limit=1000, start_timestamp=None):
    """
    Fetches history for a given timeframe from Binance.
    If start_timestamp is provided, it fetches forward from that point.
    Otherwise, it paginates backwards from now until 2020.
    """
    url = "https://api.binance.com/api/v3/klines"
    all_data = []
    
    # 🟢 FORWARD FETCH (UPDATING)
    if start_timestamp:
        print(f"\n📈 Updating {interval} history (New data since {datetime.fromtimestamp(start_timestamp/1000)})...")
        current_start = start_timestamp + 1
        while True:
            params = {'symbol': symbol, 'interval': interval, 'limit': limit, 'startTime': current_start}
            try:
                response = requests.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                if not data or len(data) <= 1: break # Last candle might be incomplete/current
                
                all_data.extend(data[:-1]) # Don't take the very last (currently forming) candle
                current_start = data[-1][0]
                print(f"  ✅ Fetched {len(all_data)} new candles...")
                time.sleep(0.1)
                if len(data) < limit: break # Reached present
            except Exception as e:
                print(f"  ❌ Error: {e}"); break
                
    # 🔴 BACKWARD FETCH (INITIAL LOAD)
    else:
        print(f"\n🚀 Fetching initial {interval} history (Back to 2020)...")
        last_end = None
        while True:
            params = {'symbol': symbol, 'interval': interval, 'limit': limit}
            if last_end: params['endTime'] = last_end - 1
            try:
                response = requests.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                if not data: break
                all_data.extend(data)
                last_end = data[0][0]
                print(f"  ✅ Total: {len(all_data)} candles... (Back to {datetime.fromtimestamp(last_end/1000)})")
                time.sleep(0.1)
                if last_end < 1577836800000: break # Jan 1, 2020
            except Exception as e:
                print(f"  ❌ Error: {e}"); break
        all_data.sort(key=lambda x: x[0])

    if not all_data: return pd.DataFrame()
    
    df = pd.DataFrame(all_data, columns=[
        'timestamp', 'open', 'high', 'low', 'close', 'volume', 
        'close_time', 'quote_asset_volume', 'number_of_trades', 
        'taker_buy_base', 'taker_buy_quote', 'ignore'
    ])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = df[col].astype(float)
    return df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]

def main():
    timeframes = {"15m": "historical_15m.csv", "1h": "historical_1h.csv", "4h": "historical_4h.csv", "1d": "historical_daily.csv"}
    
    for tf, filename in timeframes.items():
        if os.path.exists(filename):
            # Smart Update
            existing_df = pd.read_csv(filename)
            existing_df['timestamp'] = pd.to_datetime(existing_df['timestamp'])
            last_ts = int(existing_df['timestamp'].iloc[-1].timestamp() * 1000)
            
            new_data = fetch_history(interval=tf, start_timestamp=last_ts)
            if not new_data.empty:
                updated_df = pd.concat([existing_df, new_data]).drop_duplicates(subset=['timestamp'])
                updated_df.to_csv(filename, index=False)
                print(f"💾 Updated {filename} with {len(new_data)} new candles.")
            else:
                print(f"✅ {filename} is already up to date.")
        else:
            # Initial Fetch
            df = fetch_history(interval=tf)
            if not df.empty:
                df.to_csv(filename, index=False)
                print(f"💾 Saved {len(df)} candles to {filename}")

if __name__ == "__main__":
    main()
