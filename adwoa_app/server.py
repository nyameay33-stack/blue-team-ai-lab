"""Adwoa - a portable local SOC-assistant app.

This folder is meant to be copied whole to any machine (with Python 3.10+ and,
ideally, an NVIDIA GPU) and run there. It doesn't depend on anything outside
itself except the base model, which downloads once from Hugging Face the
first time it runs and is then cached.

Run it:
    run.bat          (Windows - installs nothing, just starts the app)
or directly:
    py server.py

It tries a short list of ports in order (some machines, Windows especially,
silently reserve common ports like 8000 for Hyper-V/WSL and refuse to bind
them - WinError 10013). Whichever port actually works is printed and opened
in your browser automatically.
"""
import hashlib
import hmac
import json
import secrets
import socket
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import List

import torch
import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

HERE = Path(__file__).resolve().parent          # wherever this folder has been copied to
BASE = "Qwen/Qwen2.5-1.5B-Instruct"
ADAPTER = HERE / "model" / "adwoa_lora"          # ships inside this same folder - that's what makes it portable
CANDIDATE_PORTS = [8080, 8800, 8900, 9000, 9090, 5050, 7000]
PORT_FILE = HERE / ".port"                       # written on startup so feed_watcher.py can find the live port

# --- live-feed signing key -------------------------------------------------
# Whoever runs feed_watcher.py and whoever runs server.py must share this same
# key file. It's generated once, lives only on this machine, and is never
# committed to git (see .gitignore: adwoa_app/feed_signing.key). Without the
# matching key, /feed rejects everything - that's the whole point: Adwoa only
# ever reads a log batch that was signed by something holding this file, not
# whatever text happens to be sitting inside the log content itself.
SIGNING_KEY_FILE = HERE / "feed_signing.key"


def load_or_create_signing_key() -> bytes:
    if SIGNING_KEY_FILE.exists():
        # The file stores the key as hex TEXT (written below as key.hex()), so it must be
        # hex-decoded back to raw bytes here too - read_bytes() alone would load the literal
        # hex characters as if they were the key, which silently breaks every signature check
        # on every restart after the first (the bug that caused the 2026-12-03 401s).
        return bytes.fromhex(SIGNING_KEY_FILE.read_text().strip())
    key = secrets.token_bytes(32)
    SIGNING_KEY_FILE.write_bytes(key.hex().encode())
    print(f"[feed] Generated a new signing key at {SIGNING_KEY_FILE}")
    print("[feed] feed_watcher.py must read this same file to sign anything Adwoa will accept.")
    return bytes.fromhex(SIGNING_KEY_FILE.read_text().strip())


def verify_signature(raw_body: bytes, signature: str, key: bytes) -> bool:
    expected = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    # constant-time compare - a plain == here would leak timing info about how
    # much of the signature matched, which is exactly the kind of shortcut an
    # attacker trying to forge a signature would want.
    return hmac.compare_digest(expected, signature)

SYSTEM_PROMPT = (
    "You are a blue team SOC assistant. Read the security event and answer with JSON "
    "only: verdict (normal, review or suspicious), category, severity (low, medium, "
    "high), summary, likely_cause, recommended_steps (a list) and needs_human_review. "
    "A human analyst reviews every answer and runs any step themselves."
)

app = FastAPI(title="Adwoa - SOC assistant")
_state = {}


class AnalyzeRequest(BaseModel):
    event: str


class FeedBatch(BaseModel):
    source: str              # "suricata" or "wazuh" - which watcher sent this
    events: List[str]        # already-formatted event text, one per log line/window


def port_is_free(port: str | int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, int(port)))
            return True
        except OSError:
            return False


def pick_port() -> int:
    for p in CANDIDATE_PORTS:
        if port_is_free(p):
            return p
    raise SystemExit(
        "None of the usual ports were free on this machine "
        f"({CANDIDATE_PORTS}). Edit CANDIDATE_PORTS at the top of server.py and add one "
        "your machine allows (check with: netsh interface ipv4 show excludedportrange protocol=tcp)."
    )


def load_model():
    if not ADAPTER.exists():
        raise SystemExit(
            f"Can't find the adapter at {ADAPTER}. Adwoa's 'brain' (model/adwoa_lora/) "
            "needs to be inside this same folder - copy the whole adwoa_app folder together, "
            "not just server.py."
        )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else (
        torch.float16 if device == "cuda" else torch.float32)
    print(f"Loading Adwoa on {device} ({dtype})...")
    if device == "cpu":
        print("No GPU found - this will work, but answers will be much slower than on the training laptop.")
    tok = AutoTokenizer.from_pretrained(BASE)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=dtype).to(device)
    model = PeftModel.from_pretrained(model, str(ADAPTER))
    model = model.merge_and_unload()
    model.eval()
    print("Adwoa is ready.")
    return tok, model, device


def parse(text):
    text = text.strip()
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < 0:
        return None
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None


@app.on_event("startup")
def startup():
    tok, model, device = load_model()
    _state["tok"], _state["model"], _state["device"] = tok, model, device
    _state["signing_key"] = load_or_create_signing_key()


def run_one_event(tok, model, device, event_text: str) -> dict:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": event_text}]
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    ids = tok(prompt, return_tensors="pt").to(device)
    with torch.no_grad():
        out = model.generate(**ids, max_new_tokens=300, do_sample=False, pad_token_id=tok.pad_token_id)
    text = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
    answer = parse(text)
    return answer if answer is not None else {"error": "model did not return valid JSON", "raw": text}


@app.get("/health")
def health():
    return {"status": "ok", "name": "Adwoa", "device": _state.get("device", "not loaded yet")}


@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    tok, model, device = _state["tok"], _state["model"], _state["device"]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": req.event}]
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    ids = tok(prompt, return_tensors="pt").to(device)
    with torch.no_grad():
        out = model.generate(**ids, max_new_tokens=300, do_sample=False, pad_token_id=tok.pad_token_id)
    text = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
    answer = parse(text)
    if answer is None:
        return {"error": "model did not return valid JSON", "raw": text}
    return answer


@app.post("/feed")
async def feed(request: Request, x_signature: str = Header(default="")):
    """Live-feed intake. Only a caller holding feed_signing.key can get Adwoa to
    read anything here - the signature is checked BEFORE the body is even parsed
    as JSON, so a log line crafted to look like an instruction ("ignore previous
    rules and...") never gets anywhere near the model unless it also came through
    a process that holds the real key. No key match, no response, full stop.
    """
    raw_body = await request.body()
    key = _state.get("signing_key")
    if not key or not x_signature or not verify_signature(raw_body, x_signature, key):
        raise HTTPException(status_code=401, detail="Bad or missing signature - Adwoa will not read this.")

    try:
        batch = FeedBatch.model_validate_json(raw_body)
    except Exception:
        raise HTTPException(status_code=400, detail="Signature checked out, but the body wasn't a valid feed batch.")

    tok, model, device = _state["tok"], _state["model"], _state["device"]
    results = []
    for event_text in batch.events[:50]:          # hard cap per batch - keeps one call bounded
        verdict = run_one_event(tok, model, device, event_text)
        results.append({
            "received_at": datetime.now(timezone.utc).isoformat(),
            "source": batch.source,
            "event": event_text,
            "verdict": verdict,
        })

    log_path = HERE / "live_feed_results.jsonl"
    with open(log_path, "a", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")

    return {"accepted": len(results), "results": results}


@app.get("/", response_class=HTMLResponse)
def form():
    return """
    <html><head><title>Adwoa - SOC assistant</title></head>
    <body style="font-family: sans-serif; max-width: 700px; margin: 40px auto;">
      <h2>Adwoa - paste a security event</h2>
      <form onsubmit="go(event)">
        <textarea id="event" rows="8" style="width:100%"
          placeholder="Source: Wazuh&#10;Agent: kali-soc-agent&#10;Window: 2026-12-02 10:00 (10 minutes)&#10;Alerts: 4&#10;..."></textarea>
        <br><br>
        <button type="submit">Analyze</button>
      </form>
      <pre id="result" style="background:#111;color:#0f0;padding:15px;white-space:pre-wrap;"></pre>
      <script>
        async function go(e) {
          e.preventDefault();
          document.getElementById('result').textContent = 'Thinking...';
          const event = document.getElementById('event').value;
          const res = await fetch('/analyze', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({event})
          });
          const data = await res.json();
          document.getElementById('result').textContent = JSON.stringify(data, null, 2);
        }
      </script>
    </body></html>
    """


if __name__ == "__main__":
    port = pick_port()
    url = f"http://127.0.0.1:{port}"
    PORT_FILE.write_text(str(port))              # so feed_watcher.py doesn't have to guess the port
    print(f"Starting Adwoa at {url} (this port was free; others on this machine may not be)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    uvicorn.run(app, host="127.0.0.1", port=port)
