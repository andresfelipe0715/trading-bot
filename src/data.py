import requests
import pandas as pd

def fetch_binance_ohlcv(symbol="BTCUSDT", interval="1h", limit=500, start_time=None, end_time=None):
    """
    Fetches OHLCV data from Binance Public REST API.
    Supports optional start_time and end_time in ms for date-range fetching.
    Automatically paginates to cover the full range.
    """
    all_data = []
    fetching_backwards = (end_time is not None) and (start_time is None)

    while True:
        params = f"symbol={symbol}&interval={interval}&limit={limit}"
        if start_time is not None:
            params += f"&startTime={start_time}"
        if end_time is not None:
            params += f"&endTime={end_time}"
        url = f"https://api.binance.com/api/v3/klines?{params}"

        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            print(f"Error fetching data for {interval}: {e}")
            return pd.DataFrame()

        if not data:
            break

        all_data.extend(data)

        # Binance returns at most `limit` per request
        if len(data) < limit:
            break

        if fetching_backwards:
            # Backward pagination: move end_time to oldest candle's open time - 1ms
            end_time = data[0][0] - 1
        else:
            # Forward pagination: move start_time to last candle + 1ms
            if end_time is not None:
                break  # Both start+end set; one batch is enough
            start_time = data[-1][0] + 1

    if not all_data:
        return pd.DataFrame()

    # Columns: [Open time, Open, High, Low, Close, Volume, Close time, Quote asset volume, Number of trades, Taker buy base asset volume, Taker buy quote asset volume, Ignore]
    df = pd.DataFrame(all_data, columns=[
        'timestamp', 'open', 'high', 'low', 'close', 'volume',
        'close_time', 'quote_asset_volume', 'number_of_trades',
        'taker_buy_base', 'taker_buy_quote', 'ignore'
    ])

    # Convert types
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = df[col].astype(float)

    return df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]

if __name__ == "__main__":
    df = fetch_binance_ohlcv()
    print(df.tail())
