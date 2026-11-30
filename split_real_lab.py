"""Split a real-lab test file (made by lab_pcap_window.py) into a training slice and a smaller
held-out test slice, so the model can actually learn from a real capture's shape while still
keeping some of it back for a fair, honest test.

    py split_real_lab.py --in data/finetune/lab_real_test.jsonl  --name lab_scan   --train-frac 0.7
    py split_real_lab.py --in data/finetune/svc_real_test.jsonl  --name svc_scan   --train-frac 0.7

Writes data/finetune/<name>_train.jsonl and data/finetune/<name>_realtest.jsonl.
With very few examples (fewer than --min-for-split), everything stays in the test file untouched
(you cannot honestly train AND test on a single example).
"""
import argparse
import json
import random


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--name", required=True, help="output file prefix, e.g. lab_scan -> lab_scan_train.jsonl / lab_scan_realtest.jsonl")
    ap.add_argument("--train-frac", type=float, default=0.7)
    ap.add_argument("--min-for-split", type=int, default=6, help="below this many examples, keep them all as test (too few to split honestly)")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    random.seed(args.seed)

    rows = [json.loads(l) for l in open(args.inp, encoding="utf-8")]
    random.shuffle(rows)

    if len(rows) < args.min_for_split:
        train, test = [], rows
        print(f"Only {len(rows)} example(s): too few to split honestly. All {len(rows)} stay in the test file, none used for training.")
    else:
        cut = round(len(rows) * args.train_frac)
        train, test = rows[:cut], rows[cut:]

    with open(f"data/finetune/{args.name}_train.jsonl", "w", encoding="utf-8") as fh:
        for r in train:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"data/finetune/{args.name}_realtest.jsonl", "w", encoding="utf-8") as fh:
        for r in test:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{args.inp}: {len(rows)} total -> {len(train)} to train, {len(test)} held out as real test")


if __name__ == "__main__":
    main()
