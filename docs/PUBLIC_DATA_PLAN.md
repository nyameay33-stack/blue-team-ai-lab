# Plan: train on public attack data, then test on my own lab attacks

Decision (29 Nov 2026): I can only attack machines I own and have permission to test, so my lab alone cannot show what real traffic looks like. I will train the model on public, labeled datasets that researchers captured, and then use attacks I run myself in the lab as a separate, unseen test.

## Datasets
| Dataset | What it has | Notes |
|---|---|---|
| [CIC-IDS2017](https://www.unb.ca/cic/datasets/ids-2017.html) (UNB Canadian Institute for Cybersecurity) | Five days of labeled traffic: benign, FTP and SSH brute force, DoS/DDoS, Heartbleed, web attacks, infiltration, botnet, port scan | Free for researchers, citation required (Sharafaldin, Habibi Lashkari, Ghorbani, ICISSP 2018). Two downloads: labeled CSVs for machine learning, and larger labeled flows with pcaps |
| [UNSW-NB15](https://research.unsw.edu.au/projects/unsw-nb15-dataset) (UNSW Sydney) | Modern normal traffic plus nine attack families | Second dataset to check the model is not memorising one source |

Check each dataset's license and citation request before using it, and cite it in the README.

## How it turns into training data
1. Download on my laptop (the files are large; they stay local and are never committed).
2. A converter script (`make_public_dataset.py`) samples a balanced number of flows per attack type and writes each flow as text (destination port, duration, packets, bytes, flags, rates), with the same JSON answer format as now: verdict, category, severity, summary, likely cause, recommended steps, needs human review.
3. The summaries and recommended steps per attack type are written by me, reviewed by me, and checked against the dataset's label. The label comes from the dataset, the explanation from me.
4. Split into train, validation and a held-out test set, then fine-tune the same model (one model, one command).

## What "95%" means here
- **On the public test set:** 95% or more on common attack types is a realistic target. These datasets are known to be fairly easy.
- **On my own lab attacks (the real test):** expect lower at first. Different network, different tools, different timing. This number is the honest one, and I report it separately.
- Overall accuracy can hide problems, so I also report per attack type, how many attacks are missed (recall), and how many normal flows are wrongly flagged.
- Researchers have reported labeling problems in CIC-IDS2017, so I treat the labels as good but not perfect.

## Risk and fallback
A 1.5B language model reading numeric flow features is not as strong as a classic classifier. If accuracy is too low, summarise flows over a short time window (for example, ports touched per source in 60 seconds), which is easier for a language model, and only if that fails add a small classifier whose score goes into the model's input (the same way the baseline score works today).

## Real-life attack practice (lab only, documented with Wireshark)
Attack machine: Kali (192.168.56.101). Target: my Ubuntu server (192.168.56.10). Capture on the host-only adapter in Wireshark, run each attack, then document what the packets look like next to what Suricata and Wazuh reported.
1. SYN port scan (`nmap -sS`): filter `tcp.flags.syn==1 && tcp.flags.ack==0`
2. Service scan (`nmap -sV -A`)
3. SSH password guessing against a lab-only test account with a tiny wordlist
Each attack gets a write-up in the portfolio repo with screenshots and the lab-only capture.
