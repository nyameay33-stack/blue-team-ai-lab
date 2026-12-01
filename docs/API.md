# A local API for the one model (Adwoa)

Everything so far (`evaluate.py`, `finetune.py`) runs the model from a script you kick off by hand.
`api.py` wraps the exact same loading and prompting logic in a small web server, so the model can be
tested from a browser, curl, Postman, or eventually called by another program — the first step toward
"my own server with an API" from the original project goals.

**This is not a new or different model.** It loads `model/adwoa_lora` the same way `evaluate.py` does
(same base model, same adapter, same system prompt), so whatever `evaluate.py` proved on the test
sets is what this API will say too. (The adapter folder was called `model/my_ai_lora` before 2 Dec
2026 — same model, new name.)

## 1. Install (one-time)
```
py -m pip install fastapi uvicorn
```
(`torch`, `peft`, `transformers` should already be installed from `docs/FINETUNE.md`.)

## 2. Run it
```
py api.py
```
First request after starting loads the model onto the GPU (a few seconds), same as `evaluate.py`
does at the top of a run. Leave the window open — closing it stops the server.

## 3. Test it

**In a browser:** open http://127.0.0.1:8000 — there's a plain text box, paste a security event,
click Analyze, see the JSON answer.

**From the command line (PowerShell):**
```powershell
$body = @{ event = "Source: Wazuh`nAgent: kali-soc-agent`nWindow: 2026-12-02 10:00 (10 minutes)`nAlerts: 4`nBy category: session=4`nMax level: 3" } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/analyze -Method Post -Body $body -ContentType "application/json"
```

**Health check** (confirms the server is up and which device it loaded onto):
```
curl http://127.0.0.1:8000/health
```

## 4. Testing it from another device on your home network
By default it only answers `127.0.0.1` (your own laptop). To test from your phone or another
computer on the same network:
```
py api.py --host 0.0.0.0
```
then on the other device, browse to `http://<your laptop's home IP>:8000` (the same `192.168.8.x`
address used during the home-network session). This opens the API to your whole home network, so
only run it that way while you're actually testing, not left running unattended.

## Known limits (same ones `evaluate.py` already found, not new)
- One request = one event. There's no history/session — the model has no memory between calls.
- The model only advises. Nothing in `api.py` acts on the answer automatically; something between
  this API and a real tool (Wazuh, a SOAR, a script) would need to read the response and decide what
  to actually do, and a human should still review it either way (`needs_human_review` is the model's
  own flag for that, not a reason to skip the human).
- No authentication, no rate limiting, no HTTPS — fine for testing on your own machine/network, not
  something to expose to the internet as-is.

## Next step toward "my own server with an API"
Right now this runs on the laptop (needs its GPU). Moving it to an always-on server means either:
(a) a cloud GPU instance running this same `api.py`, or (b) a CPU-only server if generation speed
without a GPU turns out to be acceptable for the use case. Worth measuring CPU-only speed on this
laptop first (`CUDA_VISIBLE_DEVICES="" py api.py`) before deciding.
