# Evaluation: model trained on grouped connections (CIC-IDS2017 GeneratedLabelledFlows) + own lab data

Test set: `data/finetune/window_test.jsonl` (492 groups of 50 connections from one source, never used in training; neighbouring groups of one source kept in the same split).

| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |
|---|---|---|---|---|---|
| ALL | 492 | 100% | 92% | 92% | 92% |
| benign | 300 | 100% | 88% | 88% | 88% |
| ddos | 26 | 100% | 100% | 100% | 100% |
| dos_goldeneye | 26 | 100% | 100% | 100% | 100% |
| dos_hulk | 26 | 100% | 100% | 100% | 100% |
| dos_slowhttptest | 10 | 100% | 100% | 90% | 100% |
| dos_slowloris | 26 | 100% | 100% | 96% | 100% |
| ftp_bruteforce | 26 | 100% | 100% | 100% | 100% |
| port_scan | 26 | 100% | 100% | 92% | 100% |
| ssh_bruteforce | 26 | 100% | 100% | 100% | 100% |

Not covered: botnet, web attacks, Heartbleed and infiltration are too rare to appear in the test split.
