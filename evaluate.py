"""Test the fine-tuned model on examples it has never seen (data/finetune/test.jsonl).

    py evaluate.py              # tuned model
    py evaluate.py --base       # untuned base model, for a before/after comparison

Reports how often the answer is valid JSON and how often verdict, category and
needs_human_review match the reference answer. Writes docs/EVALUATION.md.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "Qwen/Qwen2.5-1.5B-Instruct"
ADAPTER = "model/my_ai_lora"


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
    stats = defaultdict(lambda: defaultdict(int))
    shown = 0
    for r in rows:
        msgs, kind = r["messages"], r["meta"]["kind"]
        ref = parse(msgs[-1]["content"])
        prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
        ids = tok(prompt, return_tensors="pt").to(device)
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=300, do_sample=False,
                                 pad_token_id=tok.eos_token_id)
        text = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
        got = parse(text)
        for k in (kind, "ALL"):
            s = stats[k]
            s["n"] += 1
            if got is not None:
                s["valid_json"] += 1
                for field in ("verdict", "category", "needs_human_review"):
                    if got.get(field) == ref.get(field):
                        s[field] += 1
        if shown < args.show:
            shown += 1
            print(f"\n--- example {shown} ({kind}) ---\nREFERENCE: {msgs[-1]['content']}\nMODEL:     {text}")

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


if __name__ == "__main__":
    main()
