from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import json
import os
from datetime import datetime
from trade_manager import save_active_trade, log_signal, ACTIVE_TRADE_FILE

app = FastAPI()

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, replace with your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATE_FILE = "state.json"

@app.get("/api/state")
async def get_state():
    if not os.path.exists(STATE_FILE):
        raise HTTPException(status_code=404, detail="State file not found. Let the bot run its first cycle.")
    
    try:
        with open(STATE_FILE, "r") as f:
            content = f.read()
            if not content.strip():
                raise ValueError("State file is empty")
            data = json.loads(content)
            return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Data Sync Error: {str(e)}")

@app.post("/api/trade/take")
async def take_trade():
    """Activates the pending trade setup."""
    if not os.path.exists(STATE_FILE):
        raise HTTPException(status_code=404, detail="No active signal found.")
    
    with open(STATE_FILE, "r") as f:
        state = json.load(f)
    
    setup = state.get('trade_setup')
    if not setup:
        raise HTTPException(status_code=400, detail="No valid trade setup in current state.")
    
    trade_data = {
        "active": True,
        "direction": "LONG" if state['score'] > 0 else "SHORT",
        "entry_price": state['price'],
        "stop_loss": setup['sl'],
        "tp1": setup['tp1'],
        "tp2": setup['tp2'],
        "tp1_hit": False,
        "tp2_hit": False,
        "entry_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "confluence_score": state['score'],
        "signal_reasons": state['reasons'],
        "status": "OPEN"
    }
    
    save_active_trade(trade_data)
    
    # Update signal log to 'TAKEN'
    log_signal({**trade_data, 'user_action': 'TAKEN', 'score': state['score'], 'reasons': state['reasons'], 'entry': state['price']})
    
    return {"status": "success", "trade": trade_data}

@app.post("/api/trade/skip")
async def skip_trade():
    """Logs the pending trade as skipped."""
    if not os.path.exists(STATE_FILE):
        return {"status": "error", "message": "No active signal."}
    
    with open(STATE_FILE, "r") as f:
        state = json.load(f)
    
    log_signal({'user_action': 'SKIPPED', 'score': state.get('score', 0), 'reasons': state.get('reasons', []), 'entry': state.get('price', 0)})
    return {"status": "success"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
