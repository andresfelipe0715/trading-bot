import pandas as pd
import os
import sys
from datetime import datetime

# Ensure UTF-8 output for Windows terminals
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.detach())

def generate_summary(log_file):
    if not os.path.exists(log_file):
        print(f"ERROR: Log file '{log_file}' not found.")
        return

    df = pd.read_csv(log_file)
    if df.empty:
        print(f"ERROR: Log file '{log_file}' is empty.")
        return

    # ... (rest of the logic stays the same, using 'df')

    # 🛠️ DATA PREP
    df['timestamp_entry'] = pd.to_datetime(df['timestamp_entry'])
    df['timestamp_exit'] = pd.to_datetime(df['timestamp_exit'])
    df['year'] = df['timestamp_entry'].dt.year
    df['month'] = df['timestamp_entry'].dt.month

    # Sort chronologically to ensure drawdown and streak calcs are correct
    df = df.sort_values('timestamp_entry')

    print("\n" + "="*60)
    print("        📊 BTC BOT ADVANCED PERFORMANCE REPORT 📈        ")
    print("="*60)

    # 📅 1. DATE RANGE
    start_ts = df['timestamp_entry'].min()
    end_ts = df['timestamp_exit'].max()
    print(f"🗓️ PERIOD: {start_ts} to {end_ts}")

    # 💰 2. OVERALL P&L & DRAWDOWN
    total_pnl = df['pnl_pct'].sum()
    
    # Max Drawdown Calculation
    df['cum_pnl'] = df['pnl_pct'].cumsum()
    df['peak'] = df['cum_pnl'].cummax()
    df['drawdown'] = df['peak'] - df['cum_pnl']
    max_dd = df['drawdown'].max()
    
    # 💀 3. LOSING STREAK
    streak = 0
    max_streak = 0
    for reason in df['exit_reason']:
        if reason == 'STOP_LOSS':
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0

    print(f"\n💵 PERFORMANCE SUMMARY:")
    print(f"  Total P&L:        {total_pnl:+.2f}%")
    print(f"  Max Drawdown:    📉 {max_dd:.2f}%")
    print(f"  Max Lose Streak: 💀 {max_streak} trades")

    # 🎯 4. WIN / LOSS METRICS
    total_trades = len(df)
    tp1_wins = df[df['tp1_hit'] == True]
    full_wins = df[df['exit_reason'] == 'TP2_HIT']
    all_losses = df[df['pnl_pct'] < 0]
    all_profitable = df[df['pnl_pct'] > 0]

    win_rate = (len(tp1_wins) / total_trades * 100)
    avg_win = all_profitable['pnl_pct'].mean() if not all_profitable.empty else 0
    avg_loss = all_losses['pnl_pct'].mean() if not all_losses.empty else 0

    print(f"\n🎯 WIN/LOSS STATS:")
    print(f"  Total Trades:     {total_trades}")
    print(f"  Win Rate (TP1):   {win_rate:.1f}%")
    print(f"  Full Wins (TP2):  {len(full_wins)} ({len(full_wins)/total_trades*100:.1f}%)")
    print(f"  Avg Win Size:    🟢 {avg_win:+.2f}%")
    print(f"  Avg Loss Size:   🔴 {avg_loss:+.2f}%")
    print(f"  Expectancy:       {((win_rate/100)*avg_win) + ((1-win_rate/100)*avg_loss):+.2f}% per trade")

    # 🗓️ 5. YEARLY WIN RATE BREAKDOWN
    print(f"\n🗓️ YEARLY BREAKDOWN:")
    yearly_stats = df.groupby('year').apply(lambda x: pd.Series({
        'pnl': x['pnl_pct'].sum(),
        'win_rate': (x['tp1_hit'].sum() / len(x) * 100),
        'trades': len(x)
    }))
    for year, row in yearly_stats.iterrows():
        print(f"  {int(year)}: {int(row['trades']):<4} trades | WR: {row['win_rate']:>5.1f}% | P&L: {row['pnl']:>+8.2f}%")

    # 🔍 6. WORST TRADE INVESTIGATION
    worst = df.loc[df['pnl_pct'].idxmin()]
    print(f"\n⚠️ WORST TRADE DEEP-DIVE:")
    print(f"  Timestamp: [{worst['timestamp_entry']}]")
    print(f"  Result:    {worst['pnl_pct']:.2f}% ({worst['exit_reason']})")
    print(f"  Details:   {worst['direction']} Entry @ {worst['entry_price']} | SL @ {worst['sl_price']} | Exit @ {worst['exit_price']}")
    
    # Diagnostic note
    if worst['exit_price'] < worst['sl_price'] and worst['direction'] == 'LONG':
        print(f"  💡 NOTE: Price gapped below SL. Actual exit was {((worst['exit_price']-worst['sl_price'])/worst['sl_price']*100):.2f}% worse than intended.")
    elif worst['exit_price'] > worst['sl_price'] and worst['direction'] == 'SHORT':
        print(f"  💡 NOTE: Price gapped above SL. Actual exit was {((worst['sl_price']-worst['exit_price'])/worst['sl_price']*100):.2f}% worse than intended.")

    # 📅 7. MONTHLY BREAKDOWN
    print(f"\n📅 MONTHLY PROFITABILITY TABLE:")
    monthly = df.groupby(['year', 'month'])['pnl_pct'].sum().unstack(level=0).fillna(0)
    # Print a nice table
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    header = "Month | " + " | ".join([str(y) for y in monthly.columns])
    print(header)
    print("-" * len(header))
    for m_idx in range(1, 13):
        m_name = months[m_idx-1]
        row_str = f"{m_name:<5} | "
        if m_idx in monthly.index:
            vals = []
            for y in monthly.columns:
                val = monthly.loc[m_idx, y]
                vals.append(f"{val:>+6.1f}%")
            row_str += " | ".join(vals)
        print(row_str)

    print("\n" + "="*60 + "\n")

if __name__ == "__main__":
    import argparse
    logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
    parser = argparse.ArgumentParser(description="Generate a performance summary from a trade log.")
    parser.add_argument("filename", nargs="?", default=os.path.join(logs_dir, "backtest_log.csv"), help="The log file to analyze (default: logs/backtest_log.csv)")
    parser.add_argument("--live", action="store_true", help="Analyze backtest_log_live.csv instead")

    args = parser.parse_args()

    target_file = os.path.join(logs_dir, "backtest_log_live.csv") if args.live else args.filename
    generate_summary(target_file)
