import pandas as pd
import os
import sys

LOG_FILE = "backtest_log.csv"

def generate_summary():
    if not os.path.exists(LOG_FILE):
        print(f"❌ Log file '{LOG_FILE}' not found. Run the bot first to generate data.")
        return

    df = pd.read_csv(LOG_FILE)
    if df.empty:
        print("❌ Log file is empty.")
        return

    print("\n" + "="*50)
    print("      📈 BTC BOT BACKTEST PERFORMANCE SUMMARY      ")
    print("="*50)

    total_trades = len(df)
    full_wins = len(df[df['exit_reason'] == 'TP2_HIT'])
    tp1_wins = len(df[df['tp1_hit'] == True])
    stopped_out = len(df[df['exit_reason'] == 'STOP_LOSS'])
    
    win_rate = (tp1_wins / total_trades * 100) if total_trades > 0 else 0
    tp2_rate = (full_wins / total_trades * 100) if total_trades > 0 else 0
    
    total_pnl = df['pnl_pct'].sum()
    avg_pnl = df['pnl_pct'].mean()
    best_trade = df['pnl_pct'].max()
    worst_trade = df['pnl_pct'].min()
    avg_rr = df['rr_achieved'].mean()

    print(f"📊 OVERALL STATS:")
    print(f"  Total Trades:     {total_trades}")
    print(f"  Hit TP1 (Win %):  {tp1_wins} ({win_rate:.1f}%)")
    print(f"  Hit TP2 (Full):   {full_wins} ({tp2_rate:.1f}%)")
    print(f"  Stopped Out:      {stopped_out}")
    print(f"  Average R:R:      {avg_rr:.2f}:1")
    
    print(f"\n💰 PROFIT & LOSS:")
    print(f"  Total P&L:        {total_pnl:+.2f}%")
    print(f"  Average P&L:      {avg_pnl:+.2f}%")
    print(f"  Best Trade:       {best_trade:+.2f}%")
    print(f"  Worst Trade:      {worst_trade:+.2f}%")

    print(f"\n🎯 PERFORMANCE BY STRENGTH:")
    strength_groups = df.groupby('confluence_score')['pnl_pct'].agg(['count', 'mean', 'sum']).reset_index()
    for _, row in strength_groups.iterrows():
        print(f"  Score {int(row['confluence_score']):+}: {int(row['count'])} trades | Avg: {row['mean']:+.2f}% | Total: {row['sum']:+.2f}%")

    print("\n🚪 RECENT EXITS:")
    recent = df.tail(5)
    for _, row in recent.iterrows():
        color = "🟢" if row['pnl_pct'] > 0 else "🔴"
        print(f"  {row['timestamp_exit']} | {row['direction']} | {color} {row['pnl_pct']:+.2f}% | Exit: {row['exit_reason']}")

    print("="*50 + "\n")

if __name__ == "__main__":
    generate_summary()
