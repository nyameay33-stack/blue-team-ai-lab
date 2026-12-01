"""Fine-tune the one model: Qwen2.5-1.5B-Instruct + LoRA on the SOC dataset.

Run from the project folder (Windows):
    py finetune.py --smoke      # 2-minute check that everything works
    py finetune.py              # the real training run

Reads  data/finetune/train.jsonl and val.jsonl (made by make_dataset.py)
Writes model/adwoa_lora/ (the LoRA adapter = the part that is "my AI", named Adwoa)
       model/adwoa_lora/train_log.json
Loss is computed only on the assistant answer, not on the question.
"""
import argparse
import json
import math
import random
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

DATA = Path("data/finetune")


def read_jsonl(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line)["messages"])
    return rows


def encode(tok, messages, max_len):
    """Tokenize one example. Labels are -100 (ignored) for the prompt part."""
    prompt = tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
    full = prompt + messages[-1]["content"] + "<|im_end|>\n"
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    f_ids = tok(full, add_special_tokens=False)["input_ids"]
    if len(f_ids) > max_len:
        return None
    labels = [-100] * len(p_ids) + f_ids[len(p_ids):]
    return {"input_ids": f_ids, "labels": labels}


def batches(items, size, pad_id, shuffle):
    idx = list(range(len(items)))
    if shuffle:
        random.shuffle(idx)
    for i in range(0, len(idx), size):
        chunk = [items[j] for j in idx[i:i + size]]
        n = max(len(c["input_ids"]) for c in chunk)
        ids = [c["input_ids"] + [pad_id] * (n - len(c["input_ids"])) for c in chunk]
        lab = [c["labels"] + [-100] * (n - len(c["labels"])) for c in chunk]
        att = [[1] * len(c["input_ids"]) + [0] * (n - len(c["input_ids"])) for c in chunk]
        yield (torch.tensor(ids), torch.tensor(att), torch.tensor(lab))


@torch.no_grad()
def val_loss(model, data, pad_id, device, dtype):
    model.eval()
    total, count = 0.0, 0
    for ids, att, lab in batches(data, 2, pad_id, False):
        with torch.autocast(device_type="cuda", dtype=dtype):
            out = model(input_ids=ids.to(device), attention_mask=att.to(device), labels=lab.to(device))
        n = (lab[:, 1:] != -100).sum().item()
        total += out.loss.item() * n
        count += n
    model.train()
    return total / max(count, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
    ap.add_argument("--out", default="model/adwoa_lora")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--accum", type=int, default=8, help="gradient accumulation steps")
    ap.add_argument("--max-len", type=int, default=1024)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--train", nargs="+", default=[str(DATA / "train.jsonl")],
                    help="training file(s); give several to mix own lab data with public data")
    ap.add_argument("--val", nargs="+", default=[str(DATA / "val.jsonl")], help="validation file(s)")
    ap.add_argument("--smoke", action="store_true", help="tiny quick run to test the setup")
    args = ap.parse_args()

    random.seed(42)
    torch.manual_seed(42)

    if not torch.cuda.is_available():
        raise SystemExit(
            "No NVIDIA GPU found by PyTorch. Install the CUDA build of torch "
            "(see docs/FINETUNE.md, step 2), then run again."
        )
    device = "cuda"
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    print(f"GPU: {torch.cuda.get_device_name(0)}  precision: {dtype}")

    for name in args.train + args.val:
        if not Path(name).exists():
            raise SystemExit(f"Missing {name}. Run py make_dataset.py (own data) or py make_public_dataset.py (public data).")

    tok = AutoTokenizer.from_pretrained(args.model)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token

    train_raw = [m for f in args.train for m in read_jsonl(f)]
    val_raw = [m for f in args.val for m in read_jsonl(f)]
    random.shuffle(train_raw)
    if args.smoke:
        train_raw, val_raw, args.epochs = train_raw[:8], val_raw[:4], 1
    train = [e for e in (encode(tok, m, args.max_len) for m in train_raw) if e]
    val = [e for e in (encode(tok, m, args.max_len) for m in val_raw) if e]
    skipped = len(train_raw) - len(train)
    print(f"train {len(train)}  val {len(val)}  (skipped as too long: {skipped})")

    print("Loading base model (first run downloads about 3 GB)...")
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=dtype).to(device)
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model.config.use_cache = False

    lora = LoraConfig(
        r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora)
    for p in model.parameters():          # keep the small trainable part in full precision
        if p.requires_grad:
            p.data = p.data.float()
    model.print_trainable_parameters()

    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0)
    scaler = torch.amp.GradScaler("cuda", enabled=(dtype == torch.float16))

    steps_per_epoch = math.ceil(len(train) / args.batch / args.accum)
    total_steps = max(1, steps_per_epoch * args.epochs)
    warmup = max(1, int(0.05 * total_steps))

    def lr_at(step):
        if step < warmup:
            return args.lr * (step + 1) / warmup
        prog = (step - warmup) / max(1, total_steps - warmup)
        return args.lr * 0.5 * (1 + math.cos(math.pi * prog))

    log, best, step, t0 = [], float("inf"), 0, time.time()
    model.train()
    for epoch in range(1, args.epochs + 1):
        running, seen, micro = 0.0, 0, 0
        for ids, att, lab in batches(train, args.batch, tok.pad_token_id, True):
            with torch.autocast(device_type="cuda", dtype=dtype):
                out = model(input_ids=ids.to(device), attention_mask=att.to(device), labels=lab.to(device))
            scaler.scale(out.loss / args.accum).backward()
            running += out.loss.item()
            seen += 1
            micro += 1
            if micro % args.accum == 0 or seen == math.ceil(len(train) / args.batch):
                for g in opt.param_groups:
                    g["lr"] = lr_at(step)
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(params, 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                step += 1
                print(f"epoch {epoch}  step {step}/{total_steps}  train loss {running / seen:.4f}")
        v = val_loss(model, val, tok.pad_token_id, device, dtype)
        print(f"== epoch {epoch} done. train loss {running / seen:.4f}  val loss {v:.4f}  "
              f"({(time.time() - t0) / 60:.1f} min, GPU memory peak {torch.cuda.max_memory_allocated() / 1e9:.1f} GB)")
        log.append({"epoch": epoch, "train_loss": running / seen, "val_loss": v})
        if v < best:
            best = v
            Path(args.out).mkdir(parents=True, exist_ok=True)
            model.save_pretrained(args.out)
            tok.save_pretrained(args.out)
            print(f"   saved best adapter to {args.out}")

    meta = {"base_model": args.model, "epochs": args.epochs, "lr": args.lr, "rank": args.rank,
            "train_examples": len(train), "val_examples": len(val), "best_val_loss": best,
            "smoke_test": args.smoke, "log": log}
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "train_log.json").write_text(json.dumps(meta, indent=2))
    print("Done. Next: py evaluate.py")


if __name__ == "__main__":
    main()
