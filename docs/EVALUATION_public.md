# Evaluation: fine-tuned model (mixed training run 1, public CIC-IDS2017 test)

Test set: `data/finetune/public_test.jsonl` (324 flows never used in training; split in blocks of 100 rows).

| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |
|---|---|---|---|---|---|
| ALL | 324 | 100% | 98% | 80% | 98% |
| benign | 26 | 100% | 73% | 73% | 73% |
| botnet | 26 | 100% | 100% | 81% | 100% |
| ddos | 26 | 100% | 100% | 4% | 100% |
| dos_goldeneye | 26 | 100% | 100% | 81% | 100% |
| dos_hulk | 26 | 100% | 100% | 100% | 100% |
| dos_slowhttptest | 26 | 100% | 100% | 88% | 100% |
| dos_slowloris | 26 | 100% | 100% | 69% | 100% |
| ftp_bruteforce | 26 | 100% | 100% | 100% | 100% |
| infiltration | 9 | 100% | 100% | 89% | 100% |
| port_scan | 26 | 100% | 100% | 92% | 100% |
| ssh_bruteforce | 26 | 100% | 100% | 100% | 100% |
| web_bruteforce | 26 | 100% | 100% | 85% | 100% |
| web_sqli | 3 | 100% | 100% | 0% | 100% |
| web_xss | 26 | 100% | 100% | 88% | 100% |

Read this carefully: 92% of this test set is attacks, so the overall 98% hides the weak spot. Normal traffic is only 73% correct (about 1 in 4 normal flows wrongly flagged).
