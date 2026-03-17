import pandas_ta as ta

def calculate_indicators(df):
    """
    Calculates RSI and MACD using pandas-ta.
    """
    # RSI
    df['rsi'] = ta.rsi(df['close'], length=14)
    
    # MACD
    macd = ta.macd(df['close'])
    # pandas-ta returns MACD_12_26_9, MACDh_12_26_9, MACDs_12_26_9
    df['macd'] = macd['MACD_12_26_9']
    df['macd_signal'] = macd['MACDs_12_26_9']
    df['macd_hist'] = macd['MACDh_12_26_9']
    
    return df
