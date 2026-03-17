# 🚀 Trading Bot Quick Start Guide

Follow these three commands in **separate terminals** to get the bot running.

### 1. Start the Backend (Trading Logic)
Run the main Python script to start the analysis engine.
```powershell
python main.py
```

### 2. Start the API Gateway (New!)
This connects the bot's data to the dashboard.
```powershell
python api.py
```

### 3. Start the Frontend (Dashboard)
Navigate to the frontend folder and start the development server.
```powershell
cd frontend
npm run dev
```

---

> [!IMPORTANT]
> **One-time Model Setup**: Before running the above, make sure you have the AI model:
> `ollama pull qwen3:4b`

## 🛠️ First Time Setup?
If you haven't installed dependencies yet, run these:

**Backend:**
```powershell
pip install -r requirements.txt
```

**Frontend:**
```powershell
cd frontend
npm install
```
