import requests
import json

def analyze_signals_ollama(summary, score, reasons, prev_cycle=None):
    """
    Analyzes trading signals using a local Ollama instance.
    """
    # Suggested models:
    # 1. "llama3" (8B) - High intelligence, requires 8GB VRAM (RX 6600 is perfect)
    # 2. "llama3.2" (3B) - Blistering fast, fits on almost any GPU.
    model = "llama3" 
    url = "http://localhost:11434/api/generate"
    
    prompt = f"""
You are an expert crypto analyst. Analyze the following technical signals and provide a clear decision.

[TECHNICAL SUMMARY]
{summary}

[CONFLUENCE]
Score: {score}
Signals: {', '.join(reasons) if reasons else 'No strong signals'}

[PREVIOUS CYCLE CONTEXT]
{json.dumps(prev_cycle, indent=2) if prev_cycle else 'No previous context available.'}

INSTRUCTIONS:
1. Evaluate if the current momentum reinforces or weakens the previous signal.
2. Check if Entry Conditions are met or if Invalidation points are hit.
3. State clearly the SIGNAL STATUS (ENFORCED, PENDING, WEAKENING, INVALIDATED).
4. Provide a clear DECISION that MUST match the CONFLUENCE SCORE threshold:
   - Score >= 5: LONG
   - Score >= 3 and < 5: LEAN LONG
   - Score <= -5: SHORT
   - Score <= -3 and > -5: LEAN SHORT
   - Others: WAIT
5. ENTRY CONDITION: Must be filled in even when the decision is WAIT. If WAIT, describe what triggers a LONG or SHORT entry from this setup. Must make directional sense.
6. INVALIDATION: Always means price doing something that PROVES the signal is wrong (e.g., if Bearish, price breaking ABOVE resistance). Never state the opposite.

MARKET STRUCTURE RULES (HARD CONSTRAINTS):
1. INVALIDATION MUST BE DIRECTIONALLY OPPOSITE TO THE SIGNAL:
   - For Bearish/SHORT: Invalidation = Price breaks and closes ABOVE a specific resistance level. Never state the opposite.
   - For Bullish/LONG: Invalidation = Price breaks and closes BELOW a specific support level. Never state the opposite.
2. ENTRY CONDITION MUST BE SPECIFIC:
   - Must include a specific price level (rounded to 2 decimal places) and a specific indicator confirmation (e.g., "4H close below $X support with MACD histogram turning negative").
   - Never use vague terms like "clear break". Reference specific data.
   - If decision is WAIT, describe exactly what would trigger an entry from this setup.
3. RESISTANCE VS SUPPORT DEFINITIONS:
   - Resistance levels are ALWAYS ABOVE current price (reject/fall).
   - Support levels are ALWAYS BELOW current price (bounce/rise).
   - Never confuse the two or describe a resistance as potential support.
4. PRICE ACCURACY: All price levels provided in the summary are rounded to 2 decimal places.

ADDITIONAL CONTEXT:
- Bearish divergence at strong resistance = High Conviction.
- Bullish signal below 200 SMA = Macro headwind (reduce confidence).
- Price breaking 200 SMA = Major structural event.
- Daily + 4H merged zone = Extremely high conviction.
- Never give HIGH confidence if fighting a MAJOR Daily level or 200 SMA direction.
- Double check 200 SMA: If price is ABOVE, the SMA is below and represents macro bullish context.
- Mention the "Base Score Gate" if structure was capped because the base signal was weak.

REQUIRED OUTPUT FORMAT:
SIGNAL STATUS: [STATUS]
DECISION: [LONG/SHORT/WAIT]
CONFIDENCE: [Low/Medium/High]

REASONING:
[Your detailed reasoning]

ENTRY CONDITION: [Specific price or indicator trigger]
INVALIDATION: [Price or signal that cancels the setup]
"""

    try:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False
        }
        print(f"  💬 Sending request to Ollama ({model})...")
        response = requests.post(url, json=payload, timeout=180) # Increased to 3 minutes
        response.raise_for_status()
        return response.json().get('response', "Ollama failed to generate analysis.")
    except requests.exceptions.Timeout:
        return f"Ollama Timeout: The model ({model}) took too long to respond. Ensure the model is downloaded ('ollama pull {model}') and your PC has enough resources."
    except Exception as e:
        return f"Error connecting to Ollama: {str(e)}"
