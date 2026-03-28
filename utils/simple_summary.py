import pandas as pd
import os

df = pd.read_csv("backtest_log.csv")
print(f"Total Trades: {len(df)}")
print(f"P&L Sum: {df['pnl_pct'].sum():.2f}%")
print(f"Wins (TP1 Hit): {len(df[df['tp1_hit'] == True])}")
print(f"Losses (SL Hit): {len(df[df['sl_hit'] == True])}")
print(f"Avg R:R: {df['rr_achieved'].mean():.2f}")
print("\nRecent Trades:")
print(df[['timestamp_entry', 'direction', 'exit_reason', 'pnl_pct']].tail(5).to_string())
