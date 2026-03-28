import pandas as pd
import os
from datetime import datetime

LOG_FILE = "backtest_log.csv"

def analyze():
    if not os.path.exists(LOG_FILE):
        print("Log file missing.")
        return

    df = pd.read_csv(LOG_FILE)
    df['timestamp_entry'] = pd.to_datetime(df['timestamp_entry'])
    df['timestamp_exit'] = pd.to_datetime(df['timestamp_exit'])

    # 1. Date Range
    print(f"DEBUG: START_DATE: {df['timestamp_entry'].min()}")
    print(f"DEBUG: END_DATE: {df['timestamp_entry'].max()}")

    # 2. Max Drawdown
    df['cum_pnl'] = df['pnl_pct'].cumsum()
    df['peak'] = df['cum_pnl'].cummax()
    df['drawdown'] = df['peak'] - df['cum_pnl']
    print(f"DEBUG: MAX_DRAWDOWN: {df['drawdown'].max():.2f}%")

    # 3. Consecutive Losses
    streak = 0
    max_streak = 0
    for reason in df['exit_reason']:
        if reason == 'STOP_LOSS':
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
    print(f"DEBUG: MAX_LOSE_STREAK: {max_streak}")

    # 4. Avg Win/Loss Size
    wins = df[df['pnl_pct'] > 0]['pnl_pct']
    losses = df[df['pnl_pct'] < 0]['pnl_pct']
    print(f"DEBUG: AVG_WIN_SIZE: {wins.mean():.2f}%")
    print(f"DEBUG: AVG_LOSS_SIZE: {losses.mean():.2f}%")

    # 5. Yearly Win Rate
    df['year'] = df['timestamp_entry'].dt.year
    yearly = df.groupby('year').apply(lambda x: (x['tp1_hit'].sum() / len(x) * 100))
    print("\nDEBUG: YEARLY_WIN_RATES:")
    print(yearly)

    # 6. Worst Trade Detail
    worst = df.loc[df['pnl_pct'].idxmin()]
    print("\nDEBUG: WORST_TRADE_DETAIL:")
    print(worst)

    # 7. Monthly Table (simplified string for agent)
    df['month'] = df['timestamp_entry'].dt.month
    monthly = df.groupby(['year', 'month'])['pnl_pct'].sum().reset_index()
    print("\nDEBUG: MONTHLY_TOTAL_PNL:")
    for _, row in monthly.iterrows():
        print(f"Year {int(row['year'])} Month {int(row['month'])}: {row['pnl_pct']:+.2f}%")

if __name__ == "__main__":
    analyze()
