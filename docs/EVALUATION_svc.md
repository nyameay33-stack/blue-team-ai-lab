# Evaluation: fine-tuned model

Test set: `data/finetune/svc_real_test.jsonl` (24 examples never used in training).

| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |
|---|---|---|---|---|---|
| ALL | 24 | 100% | 88% | 79% | 88% |
| port_scan | 24 | 100% | 88% | 79% | 88% |

Small test set, so treat these numbers as a rough guide, not a final score.
