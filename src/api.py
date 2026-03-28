import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import json
import time
from datetime import datetime
from trade_manager import (
    save_active_trade,
    load_active_trade,
    clear_active_trade,
    load_bot_state,
    save_bot_state,
    update_signal_log,
    ACTIVE_TRADE_FILE,
    BOT_STATE_FILE
)

app = FastAPI()

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
STATE_FILE = os.path.join(LOGS_DIR, "state.json")

@app.get("/api/state")
async def get_state():
    if not os.path.exists(STATE_FILE):
        raise HTTPException(status_code=404, detail="State file not found. Let the bot run its first cycle.")
    
    try:
        with open(STATE_FILE, "r", encoding='utf-8') as f:
            data = json.load(f)
            
        # Mix in live bot state for accuracy
        bot_state = load_bot_state()
        data['bot_status'] = bot_state.get('state', 'IDLE')
        data['pending_signal'] = bot_state.get('pending_signal')
        data['active_trade'] = load_active_trade()
        
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Data Sync Error: {str(e)}")

@app.post("/api/trade/take")
async def take_trade():
    """Activates the pending trade setup."""
    bot_state = load_bot_state()
    pending = bot_state.get('pending_signal')
    
    if bot_state.get('state') != "SIGNAL_PENDING" or not pending:
        raise HTTPException(status_code=400, detail="No pending signal to take.")
    
    trade_data = {
        "active": True,
        "direction": pending['direction'],
        "entry_price": pending['entry'],
        "stop_loss": pending['sl'],
        "tp1": pending['tp1'],
        "tp2": pending['tp2'],
        "tp1_hit": False,
        "tp2_hit": False,
        "entry_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "confluence_score": pending['score'],
        "signal_reasons": pending['reasons'],
        "status": "OPEN"
    }
    
    save_active_trade(trade_data)
    update_signal_log(pending['timestamp'], "TAKEN", strategy="lt")
    
    # Update Bot State
    bot_state.update({
        "state": "TRADE_ACTIVE",
        "pending_signal": None
    })
    save_bot_state(bot_state)
    
    return {"status": "success", "trade": trade_data}

@app.post("/api/trade/skip")
async def skip_trade():
    """Logs the pending trade as skipped."""
    bot_state = load_bot_state()
    pending = bot_state.get('pending_signal')
    
    if not pending:
        raise HTTPException(status_code=400, detail="No pending signal to skip.")
    
    update_signal_log(pending['timestamp'], "SKIPPED", strategy="lt")
    
    # Update Bot State
    bot_state.update({
        "state": "IDLE",
        "pending_signal": None
    })
    save_bot_state(bot_state)
    
    return {"status": "success"}

@app.post("/api/trade/close")
async def close_trade():
    """Manually closes an active trade."""
    bot_state = load_bot_state()
    active_trade = load_active_trade()
    
    if bot_state.get('state') != "TRADE_ACTIVE" or not active_trade:
        raise HTTPException(status_code=400, detail="No active trade to close.")
    
    # In a real bot, we'd fetch the current price here to calculate final PnL
    # For now, we'll mark it as manually closed
    clear_active_trade()
    
    bot_state.update({
        "state": "TRADE_CLOSED",
        "close_reason": "MANUAL",
        "close_time": time.time()
    })
    save_bot_state(bot_state)
    
    return {"status": "success"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
