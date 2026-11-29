"""Build training examples from CIC-IDS2017 *with context*: one example per source address per minute.

    py make_window_dataset.py --src "C:\\Users\\WelCome\\Downloads\\GeneratedLabelledFlows"

Why: a single network flow often looks the same whether it is normal or part of a scan (see
docs/PROGRESS.md, 29 Nov 16:10). What gives an attack away is the pattern: one source touching
hundreds of ports in a minute. So the flows are grouped by source address and minute, and the
example describes the group: how many connections, how many different ports and destinations,
how many carried no data, and so on. The label is the majority label of the flows in the group.

Source and destination addresses are NOT shown to the model (otherwise it could memorise the
dataset's attacker addresses instead of learning the behaviour).

Input: the GeneratedLabelledFlows *.csv files (they have Source IP, Destination IP, Timestamp).
Output: data/finetune/window_train.jsonl, window_val.jsonl, window_test.jsonl (gitignored).

Dataset: Sharafaldin, Habibi Lashkari, Ghorbani, ICISSP 2018, Canadian Institute for Cybersecurity.
"""
import argparse
import csv
import glob
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from make_public_dataset import INFO, PORTS, make_row, norm_label


def clean(h):
    return re.sub(r"\s+", " ", h.strip()).lower()


def find(idx, *names):
    for n in names:
        if clean(n) in idx:
            return idx[clean(n)]
    return None


def fnum(row, i, default=0.0):
    if i is None or i >= len(row):
        return default
    try:
        v = float(row[i])
    except ValueError:
        return default
    return default if (math.isnan(v) or math.isinf(v)) else v


def minute_key(ts):
    """'7/7/2017 8:59' or '07/07/2017 08:59:12' -> '7/7/2017 8:59' (the minute)."""
    parts = ts.strip().split(" ")
    if len(parts) < 2:
        return ts.strip()
    hm = parts[1].split(":")
    return f"{parts[0]} {hm[0]}:{hm[1] if len(hm) > 1 else '00'}"


class Win:
    __slots__ = ("n", "dips", "dports", "ports", "zero", "dur", "fp", "bp", "fb", "bb", "syn", "rst", "ack", "psh", "fin", "labels")

    def __init__(self):
        self.n = 0
        self.dips, self.dports = set(), set()
        self.ports = Counter()
        self.zero = self.dur = self.fp = self.bp = self.fb = self.bb = 0.0
        self.syn = self.rst = self.ack = self.psh = self.fin = 0.0
        self.labels = Counter()


def describe(w):
    n = w.n
    top, topn = w.ports.most_common(1)[0]
    lines = ["Source: Traffic summary of ONE source address over one minute (addresses hidden, flow features only)",
             f"Connections (flows) opened: {n}",
             f"Different destination addresses: {len(w.dips)}",
             f"Different destination ports: {len(w.dports)}",
             f"Most used destination port: {top} ({PORTS.get(top, 'other')}), {100 * topn / n:.0f}% of connections",
             f"Connections that carried no data: {100 * w.zero / n:.0f}%",
             f"Average connection length: {w.dur / n / 1e6:.2f} s",
             f"Packets sent/received: {int(w.fp)}/{int(w.bp)}",
             f"Bytes sent/received: {int(w.fb)}/{int(w.bb)}",
             f"TCP flags per connection (average): SYN={w.syn / n:.1f} ACK={w.ack / n:.1f} PSH={w.psh / n:.1f} "
             f"FIN={w.fin / n:.1f} RST={w.rst / n:.1f}"]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="folder with the GeneratedLabelledFlows *.csv files")
    ap.add_argument("--per-class", type=int, default=80)
    ap.add_argument("--benign-train", type=int, default=600)
    ap.add_argument("--min-flows", type=int, default=1, help="skip windows with fewer connections")
    ap.add_argument("--block-minutes", type=int, default=15, help="neighbouring minutes stay in the same split")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    random.seed(args.seed)

    files = sorted(glob.glob(str(Path(args.src) / "**" / "*.csv"), recursive=True))
    if not files:
        raise SystemExit(f"No .csv files found in {args.src}")

    wins = {}                                    # (file, src, minute) -> Win
    for f in files:
        name = Path(f).name
        with open(f, encoding="latin-1", newline="") as fh:
            rd = csv.reader(fh)
            idx = {clean(h): i for i, h in enumerate(next(rd))}
            c = {"src": find(idx, "Source IP", "Src IP"), "dst": find(idx, "Destination IP", "Dst IP"),
                 "dport": find(idx, "Destination Port", "Dst Port"), "ts": find(idx, "Timestamp"),
                 "dur": find(idx, "Flow Duration"), "fp": find(idx, "Total Fwd Packets", "Tot Fwd Pkts"),
                 "bp": find(idx, "Total Backward Packets", "Tot Bwd Pkts"),
                 "fb": find(idx, "Total Length of Fwd Packets", "TotLen Fwd Pkts"),
                 "bb": find(idx, "Total Length of Bwd Packets", "TotLen Bwd Pkts"),
                 "syn": find(idx, "SYN Flag Count"), "rst": find(idx, "RST Flag Count"), "ack": find(idx, "ACK Flag Count"),
                 "psh": find(idx, "PSH Flag Count"), "fin": find(idx, "FIN Flag Count"), "label": find(idx, "Label")}
            missing = [k for k in ("src", "dst", "dport", "ts", "label") if c[k] is None]
            if missing:
                raise SystemExit(f"{name}: missing columns {missing}. Header was: {list(idx)[:12]}...")
            for row in rd:
                if len(row) <= c["label"]:
                    continue
                label = norm_label(row[c["label"]])
                if label not in INFO:
                    continue
                k = (name, row[c["src"]], minute_key(row[c["ts"]]))
                w = wins.get(k)
                if w is None:
                    w = wins[k] = Win()
                w.n += 1
                w.labels[label] += 1
                if len(w.dips) < 5000:
                    w.dips.add(row[c["dst"]])
                dp = int(fnum(row, c["dport"]))
                if len(w.dports) < 70000:
                    w.dports.add(dp)
                w.ports[dp] += 1
                fb, bb = fnum(row, c["fb"]), fnum(row, c["bb"])
                w.zero += 1 if fb + bb == 0 else 0
                w.dur += fnum(row, c["dur"])
                w.fp += fnum(row, c["fp"]); w.bp += fnum(row, c["bp"]); w.fb += fb; w.bb += bb
                w.syn += fnum(row, c["syn"]); w.rst += fnum(row, c["rst"]); w.ack += fnum(row, c["ack"])
                w.psh += fnum(row, c["psh"]); w.fin += fnum(row, c["fin"])
        print(f"read {name}  (windows so far: {len(wins)})")

    # split by time block so neighbouring minutes of one attack stay together
    def split_of(name, minute):
        m = re.match(r"(\d+)/(\d+)/(\d+) (\d+):(\d+)", minute)
        block = f"{m.group(1)}/{m.group(2)}/{m.group(3)} {m.group(4)} {int(m.group(5)) // args.block_minutes}" if m else minute
        h = int(hashlib.md5(f"{name}|{block}".encode()).hexdigest(), 16) % 100
        return "test" if h < 20 else "val" if h < 30 else "train"

    caps = {"train": args.per_class, "val": max(5, args.per_class // 8), "test": max(10, args.per_class // 3)}
    bcaps = {"train": args.benign_train, "val": args.benign_train // 8, "test": args.benign_train // 2}
    pool = defaultdict(list)
    totals, kept_windows = Counter(), Counter()
    for (name, src, minute), w in wins.items():
        if w.n < args.min_flows:
            continue
        label, cnt = w.labels.most_common(1)[0]
        purity = cnt / w.n
        if purity < 0.6:                          # mixed windows give unclear labels
            continue
        totals[label] += 1
        pool[(split_of(name, minute), label)].append((f"{name}|{src}|{minute}", describe(w)))
    out = {"train": [], "val": [], "test": []}
    for (s, label), items in pool.items():
        cap = (bcaps if label == "BENIGN" else caps)[s]
        random.shuffle(items)
        for key, text in items[:cap]:
            r = make_row(text, label, key)
            r["meta"]["source"] = "CIC-IDS2017-windows"
            out[s].append(r)
    for s in out:
        random.shuffle(out[s])
        with open(f"data/finetune/window_{s}.jsonl", "w", encoding="utf-8") as fh:
            for r in out[s]:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("\nwindows available per label:", dict(totals))
    for s in out:
        print(f"{s}: {len(out[s])} examples  {dict(Counter(r['meta']['kind'] for r in out[s]))}")


if __name__ == "__main__":
    main()
