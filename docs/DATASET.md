# Fine-tuning dataset

Built by `make_dataset.py`. Each example is a chat: a security event goes in, an analyst-style JSON answer comes out
(`verdict`, `category`, `severity`, `summary`, `likely_cause`, `recommended_steps`, `needs_human_review`).

## What is in it (28 Nov 2026)
| Kind | What | Train / Val / Test |
|---|---|---|
| `real_window` | One 10-minute window of my real Wazuh alerts (63 windows) | 53 / 3 / 7 |
| `real_alert` | One real alert type with an explanation (22 rule types plus the CIS checks) | 28 / 5 / 6 |
| `synthetic` | Attack scenarios my lab does not contain yet: SSH brute force, port scan, new privileged user, monitoring stopped, failed sudo | 62 / 12 / 10 |
| **Total** | | **143 / 20 / 23** |

Synthetic examples are flagged `synthetic: true`. They are placeholders until I have real attack data from Kali.

## How the answers were written
The rule explanations and recommended steps come from Wazuh rule documentation and standard blue team practice. I wrote them with Claude's help and I review them. They are **not** ground truth from real incidents. The window verdicts follow simple rules (account changes, five or more failed logins, baseline model flags) plus one fact confirmed by me: the 21 Nov burst was the Suricata installation.

## Known weaknesses (read before trusting any result)
- **It is small.** 186 examples teach the model the answer format and the vocabulary. They do not teach it to reason about new situations.
- **Synthetic examples come from templates.** A high score on synthetic test cases mostly proves the model memorized the templates. Judge the model on the **real** test examples first.
- **Almost no real attacks.** The real data is quiet lab activity. The 7 failed logins on 9 Nov are the closest thing to an attack pattern.
- **The Suricata format is a guess.** The synthetic Suricata examples use a made-up layout. I will rebuild them once I have real `eve.json` lines.
- **Labels may carry my mistakes.** If a step or a verdict is wrong for my lab, fix it in `make_dataset.py` and rebuild.

## How it gets better
1. Real attacks from Kali against my own lab, labeled
2. Real Suricata alerts
3. More weeks of normal data
4. Every wrong answer the model gives on a test goes back in as a corrected example

## Files
- `data/finetune/train.jsonl`, `val.jsonl`, `test.jsonl`: full dataset (kept local, built from my lab data)
- `data/finetune/sample.jsonl`: 10 examples that are safe to publish
