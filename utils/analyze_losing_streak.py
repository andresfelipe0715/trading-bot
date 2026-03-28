import pandas as pd
import os

LOG_FILE = "backtest_log.csv"

def analyze_streak():
    if not os.path.exists(LOG_FILE):
        print("Log file missing.")
        return

    df = pd.read_csv(LOG_FILE)
    
    # Identify streaks
    df['is_loss'] = df['exit_reason'] == 'STOP_LOSS'
    
    streak_id = (df['is_loss'] != df['is_loss'].shift()).cumsum()
    streaks = df[df['is_loss']].groupby(streak_id).size()
    
    if streaks.empty:
        print("No losing streaks found.")
        return
        
    longest_streak_id = streaks.idxmax()
    streak_df = df[streak_id == longest_streak_id]
    
    print(f"--- LONGEST LOSING STREAK ANALYSIS ---")
    print(f"Length: {len(streak_df)} trades")
    print(f"Start:  {streak_df.iloc[0]['timestamp_entry']}")
    print(f"End:    {streak_df.iloc[-1]['timestamp_entry']}")
    
    print("\n--- FIRST 5 TRADES ---")
    print(streak_df.head(5)[['timestamp_entry', 'direction', 'exit_reason', 'pnl_pct', 'signal_reasons']])
    
    print("\n--- LAST 5 TRADES ---")
    print(streak_df.tail(5)[['timestamp_entry', 'direction', 'exit_reason', 'pnl_pct', 'signal_reasons']])

    # Analyze common reasons
    reasons = streak_df['signal_reasons'].str.split('|').explode()
    print("\n--- TOP SIGNAL FACTORS DURING STREAK ---")
    print(reasons.value_counts().head(5))

if __name__ == "__main__":
    analyze_streak()
