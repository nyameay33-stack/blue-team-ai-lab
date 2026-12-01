"""A small local API for the one model, so it can be tested from outside a Python script
(a browser, curl, Postman, or eventually another program on the network).

Run it:
    py api.py

Then either open http://127.0.0.1:8000 in a browser (a simple test form), or send it
a security event directly:

    curl -X POST http://127.0.0.1:8000/analyze -H "Content-Type: application/json" ^
         -d "{\"event\": \"Source: Wazuh\\nAgent: kali-soc-agent\\nWindow: ...\"}"

Same model-loading and prompt pattern as evaluate.py, so the API gives the exact
same answers that script already proved out — this isn't a second, different model.
"""
import argparse
import json

import torch
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "Qwen/Qwen2.5-1.5B-Instruct"
ADAPTER = "model/my_ai_lora"
SYSTEM_PROMPT = (
    "You are a blue team SOC assistant. Read the security event and answer with JSON "
    "only: verdict (normal, review or suspicious), category, severity (low, medium, "
    "high), summary, likely_cause, recommended_steps (a list) and needs_human_review. "
    "A human analyst reviews every answer and runs any step themselves."
)

app = FastAPI(title="my-ai SOC assistant")
_state = {}  # filled in on startup: tokenizer, model, device


class AnalyzeRequest(BaseModel):
    event: str  # the security event text, same shape as a training example's "Source: ..." block


def load_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else (
        torch.float16 if device == "cuda" else torch.float32)
    print(f"Loading model on {device} ({dtype})...")
    tok = AutoTokenizer.from_pretrained(BASE)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=dtype).to(device)
    model = PeftModel.from_pretrained(model, ADAPTER)
    model = model.merge_and_unload()
    model.eval()
    print("Model ready.")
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
    return {"status": "ok", "device": _state.get("device", "not loaded yet")}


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
    # A plain test page, no JS framework, so it works with nothing installed but a browser.
    return """
    <html><head><title>my-ai SOC assistant - test</title></head>
    <body style="font-family: sans-serif; max-width: 700px; margin: 40px auto;">
      <h2>Paste a security event, see what the model says</h2>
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to reach it from another device on your network")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)
