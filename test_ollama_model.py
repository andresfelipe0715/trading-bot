import requests
import json

def test_llama():
    model = "llama3.2:3b"
    url = "http://localhost:11434/api/generate"
    
    prompt = "Reply with only the word 'OK' if you can read this."
    
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False
    }
    
    print(f"Testing model: {model}...")
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json().get('response', "").strip()
        print(f"Response: {result}")
        if "OK" in result.upper():
            print("SUCCESS: Llama 3.2 is ready.")
        else:
            print(f"FAILED: Unexpected response: {result}")
    except Exception as e:
        print(f"ERROR: Could not connect to model {model}. Error: {e}")
        print(f"Hint: Run 'ollama pull {model}' in your terminal if you haven't yet.")

if __name__ == "__main__":
    test_llama()
