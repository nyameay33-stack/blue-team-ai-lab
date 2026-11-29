# Evaluation: mixed model run 2 (more normal traffic), public test

Test set: `data/finetune/public_test.jsonl` (598 flows never used in training).

| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |
|---|---|---|---|---|---|
| ALL | 598 | 100% | 85% | 82% | 85% |
| benign | 300 | 100% | 70% | 70% | 70% |
| botnet | 26 | 100% | 96% | 69% | 96% |
| ddos | 26 | 100% | 100% | 100% | 100% |
| dos_goldeneye | 26 | 100% | 100% | 100% | 100% |
| dos_hulk | 26 | 100% | 100% | 100% | 100% |
| dos_slowhttptest | 26 | 100% | 100% | 92% | 100% |
| dos_slowloris | 26 | 100% | 100% | 100% | 100% |
| ftp_bruteforce | 26 | 100% | 100% | 100% | 100% |
| infiltration | 9 | 100% | 100% | 100% | 100% |
| port_scan | 26 | 100% | 100% | 96% | 100% |
| ssh_bruteforce | 26 | 100% | 100% | 100% | 100% |
| web_bruteforce | 26 | 100% | 100% | 85% | 100% |
| web_sqli | 3 | 100% | 100% | 0% | 100% |
| web_xss | 26 | 100% | 100% | 88% | 100% |
