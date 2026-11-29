# Evaluation: fine-tuned model

Test set: `data/finetune/test.jsonl` (24 examples never used in training).

| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |
|---|---|---|---|---|---|
| ALL | 24 | 100% | 67% | 83% | 79% |
| agent_stopped | 1 | 100% | 0% | 0% | 100% |
| new_user_sudo | 3 | 100% | 100% | 100% | 100% |
| package_burst_benign | 3 | 100% | 0% | 100% | 0% |
| real_alert | 6 | 100% | 67% | 50% | 67% |
| real_suricata | 1 | 100% | 0% | 100% | 100% |
| real_window | 7 | 100% | 100% | 100% | 100% |
| ssh_bruteforce_fail | 2 | 100% | 100% | 100% | 100% |
| sudo_failures | 1 | 100% | 0% | 100% | 100% |

Small test set, so treat these numbers as a rough guide, not a final score.
