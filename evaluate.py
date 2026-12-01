"""Test the fine-tuned model on examples it has never seen (data/finetune/test.jsonl).

    py evaluate.py              # tuned model
    py evaluate.py --base       # untuned base model, for a before/after comparison

Reports how often the answer is valid JSON and how often verdict, category and
needs_human_review match the reference answer. Writes docs/EVALUATION.md.
"""
import argparse
import json
import random
import time
from collections import defaultdict
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "Qwen/Qwen2.5-1.5B-Instruct"
ADAPTER = "model/adwoa_lora"


def parse(text):
    text = text.strip()
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < 0:
        return None
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", action="store_true", help="evaluate the untuned base model")
    ap.add_argument("--test", default="data/finetune/test.jsonl", help="test file")
    ap.add_argument("--adapter", default=ADAPTER, help="adapter folder")
    ap.add_argument("--tag", default="", help="added to the report name, e.g. public -> EVALUATION_public.md")
    ap.add_argument("--limit", type=int, default=0, help="only test this many random examples (quick trial)")
    ap.add_argument("--batch", type=int, default=8, help="answers generated at once")
    ap.add_argument("--show", type=int, default=3, help="print this many example answers")
    args = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else (
        torch.float16 if device == "cuda" else torch.float32)
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=dtype).to(device)
    if not args.base:
        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()
    label = "base model (no tuning)" if args.base else "fine-tuned model"

    rows = [json.loads(l) for l in open(args.test, encoding="utf-8") if l.strip()]
    if args.limit:
        random.seed(1)
        random.shuffle(rows)
        rows = rows[:args.limit]
    if not args.base:
        model = model.merge_and_unload()      # fold the adapter in: faster answers, same results
    tok.padding_side = "left"
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    stats = defaultdict(lambda: defaultdict(int))
    shown, done, t0 = 0, 0, time.time()
    errors = []
    for b in range(0, len(rows), args.batch):
        chunk = rows[b:b + args.batch]
        prompts = [tok.apply_chat_template(r["messages"][:-1], tokenize=False, add_generation_prompt=True) for r in chunk]
        ids = tok(prompts, return_tensors="pt", padding=True).to(device)
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=300, do_sample=False, pad_token_id=tok.pad_token_id)
        for r, o in zip(chunk, out):
            msgs, kind = r["messages"], r["meta"]["kind"]
            ref = parse(msgs[-1]["content"])
            text = tok.decode(o[ids["input_ids"].shape[1]:], skip_special_tokens=True)
            got = parse(text)
            for k in (kind, "ALL"):
                s = stats[k]
                s["n"] += 1
                if got is not None:
                    s["valid_json"] += 1
                    for field in ("verdict", "category", "needs_human_review"):
                        if got.get(field) == ref.get(field):
                            s[field] += 1
            if got is None or got.get("verdict") != ref.get("verdict") or got.get("category") != ref.get("category"):
                errors.append({"kind": kind, "input": msgs[1]["content"], "reference": ref, "model": got if got is not None else text})
            if shown < args.show:
                shown += 1
                print(f"\n--- example {shown} ({kind}) ---\nREFERENCE: {msgs[-1]['content']}\nMODEL:     {text}")
        done += len(chunk)
        el = time.time() - t0
        print(f"  {done}/{len(rows)} done, {el / 60:.1f} min elapsed, about {el / done * (len(rows) - done) / 60:.1f} min left", flush=True)

    lines = [f"# Evaluation: {label}", "",
             f"Test set: `{args.test}` ({stats['ALL']['n']} examples never used in training).", "",
             "| Group | Examples | Valid JSON | Verdict correct | Category correct | Human-review flag correct |",
             "|---|---|---|---|---|---|"]
    for k in ["ALL"] + sorted(x for x in stats if x != "ALL"):
        s = stats[k]
        pct = lambda v: f"{100 * s[v] / s['n']:.0f}%"
        lines.append(f"| {k} | {s['n']} | {pct('valid_json')} | {pct('verdict')} | {pct('category')} | {pct('needs_human_review')} |")
    lines += ["", "Small test set, so treat these numbers as a rough guide, not a final score."]
    report = "\n".join(lines)
    print("\n" + report)
    tag = f"_{args.tag}" if args.tag else ""
    name = f"EVALUATION_BASE{tag}.md" if args.base else f"EVALUATION{tag}.md"
    Path("docs").mkdir(exist_ok=True)
    Path("docs", name).write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved docs/{name}")
    ef = Path("data/finetune") / f"errors{tag}.jsonl"
    with open(ef, "w", encoding="utf-8") as fh:
        for x in errors:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"Wrong answers ({len(errors)}) saved to {ef} so we can study them")


if __name__ == "__main__":
    main()
