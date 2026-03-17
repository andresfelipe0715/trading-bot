import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()

def analyze_signals(tf_summary, score, reasons, prev_cycle=None):
    """
    Sends multi-timeframe summary and confluence score to Gemini for analysis.
    If prev_cycle is provided, includes it for continuity reasoning.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Error: GEMINI_API_KEY not found in .env file."
    
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-2.5-flash-lite')
    
    prev_context = ""
    if prev_cycle:
        prev_context = f"""
        --- PREVIOUS CYCLE CONTEXT ---
        Last Decision: {prev_cycle['decision']}
        Last Score: {prev_cycle['score']}
        Last Entry Condition: {prev_cycle['entry']}
        Last Invalidation: {prev_cycle['invalidation']}
        Price at Analysis: ${prev_cycle['price']}
        Current Price Change: {prev_cycle['price_change']:.2f}% since last cycle.
        """

    prompt = f"""
    You are a professional crypto trading agent specialized in multi-timeframe analysis.
    
    {prev_context}
    
    CONFLUENCE SCORE: {score}
    SIGNALS: {", ".join(reasons)}
    
    TIMEFRAME DETAILS:
    {tf_summary}
    
    STRICT RULES:
    1. 4H is the primary bias. Never go against a strong 4H signal.
    2. 1H neutral is okay; only hard contradictions reduce confidence.
    3. 15M BIG divergence aligned with 4H is a valid entry trigger.
    4. Do NOT use "RSI 50 crossover" as logic.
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
    4. PRICE ACCURACY: All price levels provided in the summary are already rounded to 2 decimal places. Use them exactly.

    ADDITIONAL CONTEXT:
    - Bearish divergence at strong resistance = High Conviction.
    - Bullish signal below 200 SMA = Macro headwind (reduce confidence).
    - Price breaking 200 SMA = Major structural event.
    - Daily + 4H merged zone = Extremely high conviction.
    - Never give HIGH confidence if fighting a MAJOR Daily level or 200 SMA direction.
    - Double check 200 SMA: If price is ABOVE, the SMA is below and represents macro bullish context.
    - Mention the "Base Score Gate" if structure was capped because the base signal was weak.
    
    If PREVIOUS CYCLE CONTEXT is provided, you MUST reason about it:
    - Is the previous decision still valid?
    - Has the entry condition been met or is it pending?
    - Has the invalidation condition been triggered?
    - Is new data enforcing or weakening the previous signal?
    
    RETURN FORMAT:
    SIGNAL STATUS: [ENFORCED / PENDING / WEAKENING / INVALIDATED / NEW SIGNAL] (One line explaining why)
    DECISION: [LONG / SHORT / LEAN LONG / LEAN SHORT / WAIT] - MUST match score threshold (>=5: LONG, >=3: LEAN LONG, <=-5: SHORT, <=-3: LEAN SHORT).
    CONFIDENCE: [High / Medium / Low] + one sentence why.
    REASONING: One paragraph per timeframe explaining what you see.
    ENTRY CONDITION: Must be filled in even when the decision is WAIT. If WAIT, describe what triggers a LONG or SHORT entry from this setup. Must make directional sense relative to price.
    INVALIDATION: Always means price doing something that PROVES the signal is wrong (e.g., if Bearish, price breaking ABOVE resistance). Never state the opposite.
    """
    
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error during Gemini analysis: {str(e)}"
