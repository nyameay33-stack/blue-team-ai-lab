# Blue Team AI Lab

A hands-on project to build an AI assistant that helps a blue team analyst triage security alerts.
It is built step by step in a home lab, and every stage is documented in [docs/PROGRESS.md](docs/PROGRESS.md).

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
  train.py              Stage 1: tiny intent model (learning the train / test loop)
  chat.py               Talk to the tiny model
  read_wazuh.py         Stage 3a: turns Wazuh alerts.json into a CSV table
  build_baseline.py     Stage 3b/3c: labels the dashboard export and learns a baseline of normal
  data/
    training_data.csv   Example sentences for the tiny model
    raw/sample_alerts.json   Sanitized sample of Wazuh alerts
  docs/LAB_SETUP.md     How the home SOC lab is built (start here)
  docs/PROGRESS.md      Lab journal: what I did, what broke, what I learned
```

## Status
- [x] Stage 0: Built the home SOC lab (VirtualBox, Ubuntu + Wazuh, Kali, Splunk, Suricata). See [docs/LAB_SETUP.md](docs/LAB_SETUP.md)
- [x] Stage 1: Tiny intent classifier (scikit-learn) to learn the training loop
- [x] Stage 2: Lab ready, Wazuh collecting alerts
- [x] Stage 3a: Wazuh alert reader (JSON to CSV)
- [x] Stage 3b: Exported the full alert history (1,065 alerts) from the Wazuh dashboard
- [x] Stage 3c: Auto-labeled alerts and trained a first baseline (Isolation Forest). See [docs/BASELINE_FINDINGS.md](docs/BASELINE_FINDINGS.md)
- [ ] Stage 3d: Create labeled attacks from Kali (SSH brute force, port scan) and add attack features
- [ ] Stage 4: Phishing and smishing detector
- [ ] Stage 5: Suricata alerts and network traffic detector
- [ ] Stage 6: Advisor that suggests fixes for an analyst to review
- [ ] Stage 7: Move to my own server and add an API

## How to run
```
pip install scikit-learn pandas joblib
py train.py
py chat.py
py read_wazuh.py data/raw/sample_alerts.json
py build_baseline.py        # needs your own Wazuh export in data/raw/wazuh_export.csv
```

## Data and privacy
Only data from my own lab is used. Real logs are listed in `.gitignore` and are never published.
The sample file is sanitized.

## Skills demonstrated
Wazuh (SIEM/EDR) alert analysis, MITRE ATT&CK mapping, Linux administration, VirtualBox lab networking,
SSH/SCP, Python, pandas, scikit-learn, and technical documentation.

## Author
Obed Asante Oteng, blue team and SOC learner. [LinkedIn](https://www.linkedin.com/in/obed-asante-oteng) | [Cybersecurity portfolio](https://github.com/nyameay33-stack/cybersecurity-portfolio)
