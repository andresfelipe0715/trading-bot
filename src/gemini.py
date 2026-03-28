import os
import time
import logging
from dotenv import load_dotenv
from openai import OpenAI
from openai import APITimeoutError, RateLimitError
from urllib3.exceptions import NewConnectionError, ConnectTimeoutError

from confluence import get_decision

load_dotenv()

def analyze_signals(tf_summary, score, reasons, prev_cycle=None):
    """
    Sends multi-timeframe summary and confluence score to MiniMax for analysis.
    If prev_cycle is provided, includes it for continuity reasoning.
    """
    api_key = os.getenv("MINIMAX_API_KEY")
    if not api_key:
        # Fallback mode - preserve score-based decision
        try:
            decision = get_decision(score) if isinstance(score, (int, float)) else "WAIT"
        except Exception:
            decision = "WAIT"
        reasons_str = ", ".join(reasons) if reasons and isinstance(reasons, (list, tuple)) else "none"
        return f"""FALLBACK MODE - AI UNAVAILABLE

SIGNAL STATUS: UNKNOWN (API key missing)
DECISION: {decision}
CONFIDENCE: Low - Fallback mode active, no AI analysis available.
REASONING: FALLBACK MODE - AI UNAVAILABLE. MINIMAX_API_KEY is not configured. Decision is based purely on confluence score ({score}) using standard thresholds.
ENTRY CONDITION: Review confluence signals ({reasons_str}) and await proper AI analysis for entry timing.
INVALIDATION: Monitor for significant market structure shifts that would invalidate the score-based {decision} bias."""

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.minimax.io/v1"
    )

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

    max_retries = 3
    initial_backoff = 1
    backoff_multiplier = 2

    def _build_fallback(error_msg=None):
        # Safe score validation
        try:
            decision = get_decision(score) if isinstance(score, (int, float)) else "WAIT"
        except Exception:
            decision = "WAIT"
        # Safe reasons join
        reasons_str = ", ".join(reasons) if reasons and isinstance(reasons, (list, tuple)) else "none"
        err_note = f" Error: {error_msg}" if error_msg else ""
        return f"""FALLBACK MODE - AI UNAVAILABLE

SIGNAL STATUS: UNKNOWN (AI service unavailable)
DECISION: {decision}
CONFIDENCE: Low - Fallback mode active, unable to perform AI analysis.
REASONING: FALLBACK MODE - AI UNAVAILABLE.{err_note} Decision is based purely on confluence score ({score}) using standard thresholds.
ENTRY CONDITION: Review confluence signals ({reasons_str}) and await resumption of AI analysis for proper entry timing.
INVALIDATION: Monitor for significant market structure shifts that would invalidate the score-based {decision} bias."""

    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model="MiniMax-M2.7",
                messages=[{"role": "user", "content": prompt}]
            )
            content = response.choices[0].message.content
            if content is None:
                raise ValueError("API returned None content")
            return content
        except Exception as e:
            e_str = str(e)
            if isinstance(e, (APITimeoutError, RateLimitError, NewConnectionError, ConnectTimeoutError, ConnectionError)):
                if attempt < max_retries - 1:
                    backoff = initial_backoff * (backoff_multiplier ** attempt)
                    logging.info(f"[MiniMax] Retry attempt {attempt + 1}/{max_retries} after {backoff}s backoff. Error: {e_str}")
                    time.sleep(backoff)
                    continue
            return _build_fallback(e_str)
