# Fine-tuning the one model

This is the single model of the project, named **Adwoa**: **Qwen2.5-1.5B-Instruct** (Apache 2.0 license) fine-tuned with **LoRA** on the SOC dataset. LoRA trains a small add-on (the adapter, saved in `model/adwoa_lora/`) instead of changing all 1.5 billion numbers, which is why it fits on a laptop GPU with 8 GB.

> **Renamed 2 Dec 2026:** the adapter folder was `model/my_ai_lora/` up to and including the round-4 retrain (1 Dec 2026). It's now `model/adwoa_lora/`. Older entries in `docs/PROGRESS.md` that mention `my_ai_lora` are the historical record of what the folder was actually called at the time, and are left as written rather than edited to match the new name.

## What happens when you train
1. `finetune.py` reads `data/finetune/train.jsonl` (question: a security event; answer: a JSON verdict with summary and recommended steps).
2. The model sees each example and is corrected only on the **answer** part. The question part is masked out of the loss.
3. After every epoch it measures loss on `val.jsonl` (examples it does not train on) and saves the adapter when that improves.
4. `evaluate.py` then tests it on `test.jsonl` (never used in training) and writes `docs/EVALUATION.md`.

## Steps on the Windows laptop
Shut down the Ubuntu and Kali VMs first (`sudo shutdown now` inside each), because training needs the RAM and GPU.

**1. Check the GPU.** In the VS Code terminal (PowerShell tab):
```
nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version --format=csv
```
Mine: NVIDIA GeForce RTX 5050 Laptop GPU, 8151 MiB, driver 616.56. This card is the new Blackwell generation, so it needs a PyTorch build made for **CUDA 12.8 or newer**. Older builds such as `cu124` do not support it.

**2. Install PyTorch with CUDA.** This must come before the other packages:
```
py -m pip install torch --index-url https://download.pytorch.org/whl/cu128
```
Check that it really works on this card (not just that it sees it):
```
py -c "import torch; x=torch.randn(2000,2000,device='cuda'); print(torch.cuda.is_available(), torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0), (x@x).sum().item())"
```
It must print `True`, the RTX 5050 name, `(12, 0)` and a number, with no warning about "sm_120 is not compatible". If it prints `False` or a compatibility warning, try `cu130` instead of `cu128` in the install command, and send me the output if that fails too.

**3. Install the rest.**
```
py -m pip install -r requirements-finetune.txt
```

**4. Rebuild the dataset** (only needed if the data changed):
```
py make_dataset.py
```

**5. Smoke test** (a few minutes, downloads the model the first time, about 3 GB):
```
py finetune.py --smoke
```

**6. Real training:**
```
py finetune.py
```
Expect roughly 10 to 30 minutes for 143 examples and 3 epochs. Watch the `val loss`. It should go down, then flatten.

**7. Evaluate, tuned and untuned:**
```
py evaluate.py --base
py evaluate.py
```
The difference between the two reports is the proof that the training worked.

## If something goes wrong
| Message | Meaning | Fix |
|---|---|---|
| `No NVIDIA GPU found by PyTorch` | CPU-only torch installed (the default `pip install torch` on Windows is CPU-only) | Redo step 2 |
| Warning about `sm_120` not compatible | PyTorch build too old for the RTX 5050 | Reinstall with `cu128` or `cu130` |
| `CUDA out of memory` | GPU full | Close other programs, then run `py finetune.py --batch 1 --accum 16 --max-len 768` |
| Model download fails | Hugging Face unreachable | Check internet, run again, it resumes |

## Known limits of this first version
- Only 144 training examples, about 60 of them synthetic. Expect decent JSON format and category, weaker judgment on rare cases.
- Only 2 real Suricata examples so far, and no Wireshark events yet. More come from the Kali attack tests.
- The model only advises. A human reviews every answer and runs every step.

## Training on public data too (stage 3g)
After downloading CIC-IDS2017 `MachineLearningCSV` (see PUBLIC_DATA_PLAN.md):
```
py make_public_dataset.py --src "C:\Users\WelCome\Downloads\MachineLearningCSV.md5"
```
Still one model: the public examples are added to the same training run as everything else. Report each test set separately. See the checklist below — this file is the one place the full, current list of training files is kept.

## THE FULL RETRAIN COMMAND (always use this list — do not drop a file)

**What happened once (1 Dec 2026):** across two retraining rounds, `public_train.jsonl` quietly fell out of the `--train` list while window/lab/home files kept getting added. The model wasn't being shown the public single-flow format anymore, and its public-test score silently dropped round over round (98% -> 85% -> 65%) with nobody noticing until a dedicated public-test check was finally re-run. The data itself was fine; the training command just stopped including one file.

**Lesson: every time a new real-capture or dataset file is added to this project, add it to the list below too, in the same edit.** Before running a retrain, check this list against what actually exists in `data/finetune/` and update both together.

As of 1 Dec 2026, the full list is:
```
py finetune.py ^
  --train data/finetune/train.jsonl data/finetune/window_train.jsonl data/finetune/public_train.jsonl ^
          data/finetune/lab_scan_train.jsonl data/finetune/svc_scan_train.jsonl ^
          data/finetune/home_scan_train.jsonl data/finetune/home_dos_train.jsonl data/finetune/home_normal_train.jsonl ^
  --val data/finetune/val.jsonl data/finetune/window_val.jsonl data/finetune/public_val.jsonl
```
(`^` is the PowerShell/cmd line-continuation character — fine to paste as one line instead.)

Matching evaluation sweep (one tag per test set, bump the version suffix each round):
```
py evaluate.py --test data/finetune/public_test.jsonl       --tag public_vN
py evaluate.py --test data/finetune/window_test.jsonl        --tag window_vN
py evaluate.py --test data/finetune/lab_scan_realtest.jsonl  --tag lab_scan_vN
py evaluate.py --test data/finetune/svc_scan_realtest.jsonl  --tag svc_scan_vN
py evaluate.py --test data/finetune/bf_real_test.jsonl       --tag bf_vN
py evaluate.py --test data/finetune/home_scan_realtest.jsonl   --tag home_scan_vN
py evaluate.py --test data/finetune/home_bf_realtest.jsonl     --tag home_bf_vN
py evaluate.py --test data/finetune/home_dos_realtest.jsonl    --tag home_dos_vN
py evaluate.py --test data/finetune/home_normal_realtest.jsonl --tag home_normal_vN
```
`public_test.jsonl` is the one that catches regressions others miss (it's the only single-flow-format test; everything else here is grouped-connection format) — never skip it, even when it feels like the "old" test.
