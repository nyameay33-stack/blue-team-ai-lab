# Evaluation: fine-tuned model (mixed training run 1, own lab test set)

Test set: `data/finetune/test.jsonl` (24 examples never used in training, same set as v1).

| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |
|---|---|---|---|---|---|
| ALL | 24 | 100% | 79% | 96% | 83% |
| agent_stopped | 1 | 100% | 100% | 100% | 100% |
| new_user_sudo | 3 | 100% | 100% | 100% | 100% |
| package_burst_benign | 3 | 100% | 0% | 100% | 0% |
| real_alert | 6 | 100% | 100% | 83% | 100% |
| real_suricata | 1 | 100% | 0% | 100% | 100% |
| real_window | 7 | 100% | 86% | 100% | 86% |
| ssh_bruteforce_fail | 2 | 100% | 100% | 100% | 100% |
| sudo_failures | 1 | 100% | 100% | 100% | 100% |

Tiny test set, rough guide only.
