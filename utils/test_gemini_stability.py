"""
QA Test Script for gemini.py stability fixes
Tests retry logic, fallback behavior, and edge cases
"""
import os
import sys
import time
import logging
from unittest.mock import Mock, patch, MagicMock
from io import StringIO

# Set up logging to capture retry messages
logging.basicConfig(level=logging.INFO, format='%(message)s')

# Mock environment before importing gemini
os.environ["MINIMAX_API_KEY"] = "test_key_123"

# Import after setting env
import importlib
import gemini
importlib.reload(gemini)
from gemini import analyze_signals
from confluence import get_decision

# Test results storage
test_results = []

def test(name, passed, details=""):
    status = "PASS" if passed else "FAIL"
    test_results.append((name, status, details))
    print(f"[{status}] {name}")
    if details:
        print(f"      {details}")

def run_tests():
    print("=" * 60)
    print("GEMINI.PY STABILITY FIXES - QA VALIDATION")
    print("=" * 60)

    # =========================================================
    # SCENARIO 1: API Key Missing - Fallback Mode
    # =========================================================
    print("\n--- SCENARIO 1: API Key Missing ---")

    with patch.dict(os.environ, {"MINIMAX_API_KEY": ""}):
        importlib.reload(gemini)
        from gemini import analyze_signals

        result = analyze_signals("tf_summary", 7, ["signal1", "signal2"])
        test("Returns string when API key missing", isinstance(result, str), f"Type: {type(result)}")
        test("Contains FALLBACK MODE", "FALLBACK MODE" in result)
        test("Contains DECISION: LONG (score=7)", "DECISION: LONG" in result)
        test("Contains 'API key missing'", "API key missing" in result)

    # =========================================================
    # SCENARIO 2: API Timeout - Retry then Fallback
    # =========================================================
    print("\n--- SCENARIO 2: API Timeout with Retry ---")

    # Reset module state
    os.environ["MINIMAX_API_KEY"] = "test_key_123"
    importlib.reload(gemini)
    from gemini import analyze_signals

    from openai import APITimeoutError

    retry_times = []

    def mock_sleep(duration):
        retry_times.append(duration)

    with patch.object(time, 'sleep', mock_sleep):
        with patch('gemini.OpenAI') as mock_openai:
            mock_client = MagicMock()
            mock_request = MagicMock()
            mock_client.chat.completions.create.side_effect = APITimeoutError(mock_request)
            mock_openai.return_value = mock_client

            result = analyze_signals("tf_summary", 5, ["signal1"])

            test("Returns string after timeout", isinstance(result, str), f"Type: {type(result)}")
            test("Contains FALLBACK MODE", "FALLBACK MODE" in result)
            test("Contains DECISION: LONG (score=5)", "DECISION: LONG" in result)
            # max_retries=3 means attempts 0,1,2. Only attempts 0 and 1 sleep (attempt 2 is last, no sleep before fallback)
            test("Retry backoff sleeps = 2 (attempts 0,1)", len(retry_times) == 2,
                 f"Backoffs: {retry_times}")
            test("Backoff is exponential (1, 2)", retry_times == [1, 2],
                 f"Backoffs: {retry_times}")

    # =========================================================
    # SCENARIO 3: Rate Limit (429) - Retry with Backoff
    # =========================================================
    print("\n--- SCENARIO 3: Rate Limit (429) ---")

    importlib.reload(gemini)
    from gemini import analyze_signals
    from openai import RateLimitError

    retry_times = []

    def mock_sleep(duration):
        retry_times.append(duration)

    # Create a mock response for RateLimitError
    mock_response = MagicMock()
    mock_rate_limit_error = RateLimitError("Rate limited", response=mock_response, body={"error": "rate_limited"})

    with patch.object(time, 'sleep', mock_sleep):
        with patch('gemini.OpenAI') as mock_openai:
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = mock_rate_limit_error
            mock_openai.return_value = mock_client

            result = analyze_signals("tf_summary", -6, ["bearish_signal"])

            test("Returns string after rate limit", isinstance(result, str))
            test("Contains FALLBACK MODE", "FALLBACK MODE" in result)
            test("Contains DECISION: SHORT (score=-6)", "DECISION: SHORT" in result)
            # max_retries=3 means attempts 0,1,2. Only attempts 0 and 1 sleep
            test("Retry backoff sleeps = 2", len(retry_times) == 2,
                 f"Backoffs: {retry_times}")
            test("Backoff is exponential (1, 2)", retry_times == [1, 2],
                 f"Backoffs: {retry_times}")

    # =========================================================
    # SCENARIO 4: API Returns Valid Response
    # =========================================================
    print("\n--- SCENARIO 4: API Returns Valid Response ---")

    importlib.reload(gemini)
    from gemini import analyze_signals

    with patch('gemini.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "DECISION: LONG\nCONFIDENCE: High\nREASONING: Test"
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        result = analyze_signals("tf_summary", 5, ["signal1"])

        test("Returns string on success", isinstance(result, str))
        test("Returns AI response content", "DECISION: LONG" in result)

    # =========================================================
    # SCENARIO 5: API Returns Empty/None Content
    # =========================================================
    print("\n--- SCENARIO 5: API Returns None Content ---")

    importlib.reload(gemini)
    from gemini import analyze_signals

    with patch('gemini.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = None  # None content!
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        result = analyze_signals("tf_summary", 5, ["signal1"])

        test("Returns None when content is None", result is None,
             f"Result: {result}")

    # =========================================================
    # SCENARIO 6: ConnectionError (built-in)
    # =========================================================
    print("\n--- SCENARIO 6: ConnectionError (built-in) ---")

    importlib.reload(gemini)
    from gemini import analyze_signals

    retry_times = []

    def mock_sleep(duration):
        retry_times.append(duration)

    with patch.object(time, 'sleep', mock_sleep):
        with patch('gemini.OpenAI') as mock_openai:
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = ConnectionError("Connection failed")
            mock_openai.return_value = mock_client

            result = analyze_signals("tf_summary", 3, ["signal1"])

            test("Returns string on ConnectionError", isinstance(result, str))
            test("Contains FALLBACK MODE", "FALLBACK MODE" in result)
            test("Contains DECISION: LEAN LONG (score=3)", "DECISION: LEAN LONG" in result)
            test("Retries 2 times on ConnectionError (attempt 2 falls through)", len(retry_times) == 2)

    # =========================================================
    # EDGE CASE 1: Score is None
    # =========================================================
    print("\n--- EDGE CASE 1: Score is None ---")

    with patch.dict(os.environ, {"MINIMAX_API_KEY": ""}):
        importlib.reload(gemini)
        from gemini import analyze_signals

        try:
            result = analyze_signals("tf_summary", None, ["signal1"])
            test("Handles None score", False,
                 "Should have raised error but returned: " + str(result))
        except Exception as e:
            test("Raises TypeError on None score", isinstance(e, TypeError),
                 f"Exception: {type(e).__name__}: {e}")

    # =========================================================
    # EDGE CASE 2: Score is String
    # =========================================================
    print("\n--- EDGE CASE 2: Score is String ---")

    with patch.dict(os.environ, {"MINIMAX_API_KEY": ""}):
        importlib.reload(gemini)
        from gemini import analyze_signals

        try:
            result = analyze_signals("tf_summary", "not_a_number", ["signal1"])
            test("Handles string score", False,
                 "Should have raised error but returned: " + str(result))
        except Exception as e:
            test("Raises TypeError on string score", isinstance(e, TypeError),
                 f"Exception: {type(e).__name__}: {e}")

    # =========================================================
    # EDGE CASE 3: Reasons is None
    # =========================================================
    print("\n--- EDGE CASE 3: Reasons is None ---")

    with patch.dict(os.environ, {"MINIMAX_API_KEY": ""}):
        importlib.reload(gemini)
        from gemini import analyze_signals

        try:
            result = analyze_signals("tf_summary", 5, None)
            test("Handles None reasons", False,
                 "Should have raised error but returned: " + str(result))
        except Exception as e:
            test("Raises TypeError on None reasons", isinstance(e, TypeError),
                 f"Exception: {type(e).__name__}: {e}")

    # =========================================================
    # EDGE CASE 4: Reasons is Empty List
    # =========================================================
    print("\n--- EDGE CASE 4: Reasons is Empty List ---")

    with patch.dict(os.environ, {"MINIMAX_API_KEY": ""}):
        importlib.reload(gemini)
        from gemini import analyze_signals

        result = analyze_signals("tf_summary", 5, [])
        test("Handles empty reasons list", isinstance(result, str))
        test("Contains empty parentheses for empty reasons", "signals ()" in result or "signals()" in result,
             "Empty list produces () in entry condition")

    # =========================================================
    # EDGE CASE 5: time.sleep Interruption
    # =========================================================
    print("\n--- EDGE CASE 5: time.sleep Interruption ---")

    importlib.reload(gemini)
    from gemini import analyze_signals
    from openai import APITimeoutError

    def mock_sleep_interrupt(duration):
        raise KeyboardInterrupt("Sleep interrupted")

    with patch.object(time, 'sleep', mock_sleep_interrupt):
        with patch('gemini.OpenAI') as mock_openai:
            mock_client = MagicMock()
            mock_request = MagicMock()
            mock_client.chat.completions.create.side_effect = APITimeoutError(mock_request)
            mock_openai.return_value = mock_client

            try:
                result = analyze_signals("tf_summary", 5, ["signal1"])
                test("Handles sleep interruption", False,
                     "Should have raised KeyboardInterrupt")
            except KeyboardInterrupt:
                test("KeyboardInterrupt bubbles up", True)
            except Exception as e:
                test("Handles sleep interruption", False,
                     f"Wrong exception: {type(e).__name__}: {e}")

    # =========================================================
    # EDGE CASE 6: prev_cycle is malformed
    # =========================================================
    print("\n--- EDGE CASE 6: Malformed prev_cycle ---")

    importlib.reload(gemini)
    from gemini import analyze_signals

    with patch('gemini.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "DECISION: LONG\n"
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        # prev_cycle with missing fields
        bad_prev = {"decision": "LONG"}  # Missing score, entry, invalidation, price
        try:
            result = analyze_signals("tf_summary", 5, ["signal1"], prev_cycle=bad_prev)
            test("Handles malformed prev_cycle", False,
                 "Should have raised KeyError but returned: " + str(result))
        except KeyError as e:
            test("Raises KeyError on malformed prev_cycle", True,
                 f"Missing key: {e}")
        except Exception as e:
            test("Raises KeyError on malformed prev_cycle", False,
                 f"Wrong exception: {type(e).__name__}: {e}")

    # =========================================================
    # EDGE CASE 7: Unknown Exception Type (not in tuple)
    # =========================================================
    print("\n--- EDGE CASE 7: Unknown Exception Type ---")

    importlib.reload(gemini)
    from gemini import analyze_signals

    with patch('gemini.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = ValueError("Unknown error")
        mock_openai.return_value = mock_client

        result = analyze_signals("tf_summary", 5, ["signal1"])
        test("Falls back on unknown exception type", isinstance(result, str))
        test("Contains error message", "Unknown error" in result)

    # =========================================================
    # VERIFY: parse_ai_response can parse fallback response
    # =========================================================
    print("\n--- VERIFY: parse_ai_response handles fallback ---")

    import sys
    sys.path.insert(0, r"C:\Users\Andres\Desktop\personal apps\trading-bot")
    from main import parse_ai_response

    fallback_response = """FALLBACK MODE - AI UNAVAILABLE

SIGNAL STATUS: UNKNOWN (AI service unavailable)
DECISION: LONG
CONFIDENCE: Low - Fallback mode active, unable to perform AI analysis.
REASONING: FALLBACK MODE - AI UNAVAILABLE.
ENTRY CONDITION: Review confluence signals (signal1, signal2) and await resumption of AI analysis for proper entry timing.
INVALIDATION: Monitor for significant market structure shifts."""

    decision, entry, invalidation = parse_ai_response(fallback_response)
    test("parse_ai_response extracts DECISION", decision == "LONG",
         f"Decision: {decision}")
    test("parse_ai_response extracts ENTRY", entry != "None",
         f"Entry: {entry}")
    test("parse_ai_response extracts INVALIDATION", invalidation != "None",
         f"Invalidation: {invalidation}")

    # =========================================================
    # PRINT SUMMARY
    # =========================================================
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, s, _ in test_results if s == "PASS")
    failed = sum(1 for _, s, _ in test_results if s == "FAIL")
    total = len(test_results)

    for name, status, details in test_results:
        print(f"  [{status}] {name}")
        if details and status == "FAIL":
            print(f"         DETAILS: {details}")

    print(f"\nTotal: {total} | Passed: {passed} | Failed: {failed}")

    # =========================================================
    # EDGE CASES IDENTIFIED
    # =========================================================
    print("\n" + "=" * 60)
    print("EDGE CASES & HIDDEN RISKS IDENTIFIED")
    print("=" * 60)

    risks = [
        ("HIGH", "score=None -> TypeError in get_decision()",
         "If confluence score is None, get_decision(None) raises TypeError: '<=' not supported between instances of 'int' and 'NoneType'"),
        ("HIGH", "score='string' -> TypeError in get_decision()",
         "If score is passed as string, get_decision raises TypeError"),
        ("HIGH", "reasons=None -> TypeError in ', '.join(reasons)",
         "Line 28 and 128: ', '.join(None) raises TypeError"),
        ("HIGH", "response.choices[0].message.content=None -> returns None",
         "When API returns valid response but content is None, function returns None instead of fallback"),
        ("MEDIUM", "time.sleep() interruption -> unhandled KeyboardInterrupt",
         "If sleep is interrupted during retry backoff, KeyboardInterrupt bubbles up uncaught"),
        ("MEDIUM", "Unknown exception types -> immediate fallback without retry",
         "ValueError, OSError, etc. are NOT in the caught tuple, so they fallback immediately without retry"),
        ("LOW", "Empty reasons list -> ', '.join([]) works fine",
         "This is actually handled correctly - returns empty string in that position"),
        ("LOW", "prev_cycle with missing keys -> KeyError in f-string",
         "If prev_cycle is provided but missing keys like 'price', f-string formatting raises KeyError"),
    ]

    for severity, issue, description in risks:
        print(f"\n[{severity}] {issue}")
        print(f"         {description}")

    return failed == 0

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
