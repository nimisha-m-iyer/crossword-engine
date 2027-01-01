"""Ask a local model (Ollama) for JSON. Replies are cached, so reruns are instant."""
import hashlib
import json
import urllib.request
from pathlib import Path

MODEL = "qwen3.5:4b"
URL = "http://localhost:11434/api/chat"

def read_json(text):
    """Pull the JSON out of a reply, ignoring any words around it."""
    starts = [i for i in (text.find("["), text.find("{")) if i >= 0]
    if not starts:
        raise ValueError("no JSON in reply")
    result, _ = json.JSONDecoder().raw_decode(text[min(starts):])
    return result

def ask_json(prompt):
    Path("cache").mkdir(exist_ok=True)
    saved = Path("cache", hashlib.sha256((MODEL + prompt).encode()).hexdigest() + ".json")
    if saved.exists():
        return json.loads(saved.read_text(encoding="utf-8"))
    body = {"model": MODEL, "stream": False, "think": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"num_ctx": 12288, "temperature": 0.4}}
    for attempt in range(3):
        request = urllib.request.Request(
            URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=1800) as response:
                result = read_json(json.load(response)["message"]["content"])
            saved.write_text(json.dumps(result), encoding="utf-8")
            return result
        except ValueError:
            print("  unreadable reply, trying again...")
        except OSError as error:
            raise SystemExit(f"Cannot reach Ollama. Is it running? {error}")
    raise SystemExit("The model did not return usable JSON")