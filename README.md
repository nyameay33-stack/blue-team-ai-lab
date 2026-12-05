# Blue Team AI Lab

A hands-on project to build an AI assistant that helps a blue team analyst triage security alerts.
It is built step by step in a home lab, and every stage is documented in [docs/PROGRESS.md](docs/PROGRESS.md).

**What Adwoa actually is: an AI-assisted alert triage / SOC analyst copilot — not a threat hunter.**
She is handed an already-summarized window of alerts (built by `feed_watcher.py` / `wazuh_feed_watcher.py`) and classifies it: normal vs. needs review, category, severity, likely cause, recommended steps. That's the same job a Tier-1 SOC analyst does working an alert queue. She does not query raw logs herself, correlate across hosts/time on her own, or go looking for things nobody alerted on — that would be threat hunting, which is a different, more autonomous capability this project does not have yet.

## Goal
- Read and interpret logs from **Wazuh**, **Suricata** and **Wireshark**
- Detect **phishing** and **smishing** messages
- Spot unusual network activity
- Recommend fixes. A human analyst reviews every recommendation and runs it (human in the loop)

## Lab setup
| Part | Details |
|---|---|
| Host | Windows laptop |
| Hypervisor | VirtualBox |
| VM 1 | Ubuntu Server 24.04 running Wazuh 4.14 (manager, indexer, dashboard) |
| VM 2 | Kali Linux, used only to generate labeled test traffic against my own lab |
| Also in the lab | Splunk (log search) and Suricata (network monitoring of my own network). Details in [docs/LAB_SETUP.md](docs/LAB_SETUP.md) and the [portfolio write-up](https://github.com/nyameay33-stack/cybersecurity-portfolio/tree/main/labs/home-soc-lab) |
| Access | SSH and SCP from Windows through a NAT port forward (host 2222 to guest 22) |

## Project structure
```
my-ai/
  finetune.py           THE model: LoRA fine-tune of Qwen2.5-1.5B-Instruct (see docs/FINETUNE.md)
  evaluate.py           Tests the model on unseen examples, writes docs/EVALUATION.md
  train.py              Helper: trains the small baseline whose score is one line in the model's input
  score.py              Runs the trained model on a new export without retraining
  features.py           Shared labeling and windowing code
  make_dataset.py       Builds the fine-tuning dataset from my Wazuh alerts
  read_wazuh.py         Stage 3a: turns Wazuh alerts.json into a CSV table
  data/
    raw/sample_alerts.json   Sanitized sample of Wazuh alerts
  docs/LAB_SETUP.md     How the home SOC lab is built (start here)
  docs/DESIGN.md        Design decision: one model for everything
  docs/DATASET.md       The fine-tuning dataset: contents and known weaknesses
  docs/PROGRESS.md      Lab journal: what I did, what broke, what I learned
```

## Status
- [x] Stage 0: Built the home SOC lab (VirtualBox, Ubuntu + Wazuh, Kali, Splunk, Suricata). See [docs/LAB_SETUP.md](docs/LAB_SETUP.md)
- [x] Stage 1: Tiny intent classifier (scikit-learn) to learn the training loop. Retired once the real model replaced it
- [x] Stage 2: Lab ready, Wazuh collecting alerts
- [x] Stage 3a: Wazuh alert reader (JSON to CSV)
- [x] Stage 3b: Exported the full alert history (1,065 alerts) from the Wazuh dashboard
- [x] Stage 3c: Auto-labeled alerts and trained a first baseline (Isolation Forest). See [docs/BASELINE_FINDINGS.md](docs/BASELINE_FINDINGS.md)
- [x] Stage 3e: First fine-tuning dataset (186 examples). See [docs/DATASET.md](docs/DATASET.md)
- [x] Stage 3f (code): Fine-tuning and evaluation scripts written. See [docs/FINETUNE.md](docs/FINETUNE.md)
- [x] Stage 3f (run): Version 1 trained on my laptop (RTX 5050, 8 GB). Verdict accuracy on unseen examples 29% -> 67%, category 25% -> 83%. See [docs/EVALUATION.md](docs/EVALUATION.md) and [docs/EVALUATION_BASE.md](docs/EVALUATION_BASE.md)
- [ ] Stage 3d: Create labeled attacks from Kali (port scan done, captured with tcpdump and detected by Suricata including my own rule, see [docs/LAB_SYN_SCAN.md](docs/LAB_SYN_SCAN.md); SSH brute force done, caught by auth.log, Wazuh, Suricata and Wireshark, see [docs/LAB_SSH_BRUTEFORCE.md](docs/LAB_SSH_BRUTEFORCE.md); service scan next) and add attack features
- [x] Stage 3g (CIC-IDS2017: `make_public_dataset.py` single flows, `make_window_dataset.py` grouped connections; grouped test: attacks 100%, normal 88%; own lab test verdict 96%): Train on public attack datasets (CIC-IDS2017, UNSW-NB15) and test on my own lab attacks. See [docs/PUBLIC_DATA_PLAN.md](docs/PUBLIC_DATA_PLAN.md)
- [ ] Stage 4: Phishing and smishing detector
- [ ] Stage 5: Suricata alerts and network traffic detector
- [ ] Stage 6: Advisor that suggests fixes for an analyst to review
- [ ] Stage 7: Move to my own server and add an API

## How to run
```
pip install scikit-learn pandas joblib
py read_wazuh.py data/raw/sample_alerts.json   # try the alert reader on the sample
py train.py                                    # needs your own Wazuh export in data/raw/wazuh_export.csv
py score.py data\raw\new_export.csv            # score a newer export with the saved model
py make_dataset.py                             # build the fine-tuning dataset (run train.py first)
py finetune.py --smoke                         # quick test of the fine-tuning setup, then: py finetune.py
py evaluate.py                                 # test the tuned model (add --base for the untuned one)
```

## Data and privacy
Only data from my own lab is used. Real logs are listed in `.gitignore` and are never published.
The sample file is sanitized.

## Skills demonstrated
Wazuh (SIEM/EDR) alert analysis, MITRE ATT&CK mapping, Linux administration, VirtualBox lab networking,
SSH/SCP, Python, pandas, scikit-learn, and technical documentation.

## Author
Obed Asante Oteng, blue team and SOC learner. [LinkedIn](https://www.linkedin.com/in/obed-asante-oteng) | [Cybersecurity portfolio](https://github.com/nyameay33-stack/cybersecurity-portfolio)

## Credits
Built on [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) by the Qwen team at Alibaba Cloud (Apache 2.0 license). The LoRA adapter, dataset and lab are my own work.

- Public data: CIC-IDS2017, Sharafaldin, Habibi Lashkari, Ghorbani, "Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization", ICISSP 2018, Canadian Institute for Cybersecurity, University of New Brunswick.
