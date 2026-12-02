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
import json
import socket
import webbrowser
from pathlib import Path

import torch
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

HERE = Path(__file__).resolve().parent          # wherever this folder has been copied to
BASE = "Qwen/Qwen2.5-1.5B-Instruct"
ADAPTER = HERE / "model" / "adwoa_lora"          # ships inside this same folder - that's what makes it portable
CANDIDATE_PORTS = [8080, 8800, 8900, 9000, 9090, 5050, 7000]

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
    print(f"Starting Adwoa at {url} (this port was free; others on this machine may not be)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    uvicorn.run(app, host="127.0.0.1", port=port)
