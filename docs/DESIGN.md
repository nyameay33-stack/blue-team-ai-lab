# Design: one model for everything

**Decision (28 Nov 2026):** the project trains a single model that handles every kind of security event, and that one model file is what gets moved to my own server and put behind an API.

## How one model can cover different data
Every source is converted into the same simple record, an **event**:

| Field | Example |
|---|---|
| `source` | wazuh, suricata, wireshark, email, sms |
| `text` | "PAM: User login failed." / "ET SCAN Nmap Scripting Engine" / the text of an SMS |
| `numbers` | alerts per 10 minutes, severity level, ports, bytes (whatever the source has) |
| `label` | normal, brute_force, port_scan, phishing, smishing, malware, ... |

One training script reads all the sources, builds events, and trains one model on them. The model predicts a label and a confidence for any new event, whatever its source. Unusual-activity detection (the Isolation Forest baseline) is part of the same model file.

## Build order (each step retrains the same model)
1. Wazuh alerts from the dashboard export (done, baseline)
2. Labeled attacks from Kali against my own lab (SSH brute force, port scan)
3. Suricata `eve.json` alerts
4. Public phishing and smishing datasets
5. Wireshark and network flow features
6. Advisor: turns a prediction into plain-language steps for an analyst to review and run (human in the loop)

## Rules
- One entry point to train: `py train.py`. One model file: `model/my_ai.joblib`.
- Only data from my own lab or public datasets. Real logs stay out of Git.
- Every new data source gets a journal entry in [PROGRESS.md](PROGRESS.md).

## Moving to my own server
1. Copy the project folder and `model/my_ai.joblib` to the server.
2. Run `py train.py` there whenever there is new data.
3. Add a small API (`api.py`) so the model can be called from anywhere.
4. Protect the API with authentication and HTTPS before exposing it.

## Honest limits
- A classic model learns patterns, it does not write explanations. Step 6 needs a language model. If I fine-tune one, it becomes part of this same single model, trained and deployed the same way.
- A model is only as good as its labels. Attack examples from my lab come first because the current data has none.

## Fine-tuning plan (added 28 Nov 2026)
- Base model: Qwen2.5-1.5B-Instruct. Method: LoRA. Hardware: RTX with 8 GB, trained on my own laptop.
- Input: an event as text (source, agent, rules, counts, baseline signal). Output: JSON with verdict, category, severity, explanation and steps.
- The Isolation Forest baseline stays as a signal that is written into the event text. It is not a second model to deploy.
- When the fine-tune works, `train.py` becomes the fine-tuning command so there is still one model and one command.
