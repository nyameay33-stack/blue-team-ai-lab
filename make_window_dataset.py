"""Build training examples from CIC-IDS2017 *with context*: one example per group of 50 connections from one source address.

    py make_window_dataset.py --src "C:\\Users\\WelCome\\Downloads\\GeneratedLabelledFlows"

Why: a single network flow often looks the same whether it is normal or part of a scan (see
docs/PROGRESS.md, 29 Nov 16:10). What gives an attack away is the pattern: one source touching
hundreds of ports in a minute. So the flows are grouped by source address (50 connections in a row from the same source), and the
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
    __slots__ = ("n", "dips", "dports", "ports", "zero", "dur", "fp", "bp", "fb", "bb", "syn", "rst", "ack", "psh", "fin", "labels", "first", "last")

    def __init__(self):
        self.n = 0
        self.dips, self.dports = set(), set()
        self.ports = Counter()
        self.zero = self.dur = self.fp = self.bp = self.fb = self.bb = 0.0
        self.syn = self.rst = self.ack = self.psh = self.fin = 0.0
        self.labels = Counter()
        self.first = self.last = None


def minutes_between(a, b):
    try:
        da, ta = a.rsplit(" ", 1)
        db, tb = b.rsplit(" ", 1)
        if da != db:
            return None
        ha, ma = (int(x) for x in ta.split(":"))
        hb, mb = (int(x) for x in tb.split(":"))
        d = (hb * 60 + mb) - (ha * 60 + ma)
        return d if d >= 0 else d + 720
    except Exception:
        return None


def describe(w):
    n = w.n
    top, topn = w.ports.most_common(1)[0]
    lines = ["Source: Traffic summary of ONE source address, its latest group of connections (addresses hidden, flow features only)",
             f"Connections (flows) in this group: {n}",
             f"Time covered: about {minutes_between(w.first, w.last) if minutes_between(w.first, w.last) is not None else 0} minute(s)",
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
    ap.add_argument("--chunk", type=int, default=50, help="connections per group")
    ap.add_argument("--min-flows", type=int, default=5, help="skip groups with fewer connections")
    ap.add_argument("--block", type=int, default=10, help="groups in a row from one source that stay in the same split")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    random.seed(args.seed)

    files = sorted(glob.glob(str(Path(args.src) / "**" / "*.csv"), recursive=True))
    if not files:
        raise SystemExit(f"No .csv files found in {args.src}")

    groups = []                                  # (file, src, group number, label counter, text)
    for f in files:
        name = Path(f).name
        cur, count = {}, Counter()               # open group per source, groups finished per source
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

            def close(src):
                w = cur.pop(src)
                if w.n >= args.min_flows:
                    groups.append((name, src, count[src], w.labels, describe(w)))
                count[src] += 1

            for row in rd:
                if len(row) <= c["label"]:
                    continue
                label = norm_label(row[c["label"]])
                if label not in INFO:
                    continue
                src = row[c["src"]]
                w = cur.get(src)
                if w is None:
                    w = cur[src] = Win()
                m = minute_key(row[c["ts"]])
                if w.first is None:
                    w.first = m
                w.last = m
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
                if w.n >= args.chunk:
                    close(src)
            for src in list(cur):
                close(src)
        print(f"read {name}  (groups so far: {len(groups)})")

    # neighbouring groups from one source stay in the same split (they are near-copies of each other)
    def split_of(name, src, number):
        h = int(hashlib.md5(f"{name}|{src}|{number // args.block}".encode()).hexdigest(), 16) % 100
        return "test" if h < 20 else "val" if h < 30 else "train"

    caps = {"train": args.per_class, "val": max(5, args.per_class // 8), "test": max(10, args.per_class // 3)}
    bcaps = {"train": args.benign_train, "val": args.benign_train // 8, "test": args.benign_train // 2}
    pool = defaultdict(list)
    totals = Counter()
    for name, src, number, labels, text in groups:
        label, cnt = labels.most_common(1)[0]
        if cnt / sum(labels.values()) < 0.6:      # mixed groups give unclear labels
            continue
        totals[label] += 1
        pool[(split_of(name, src, number), label)].append((f"{name}|{src}|{number}", text))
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
    print("\ngroups available per label:", dict(totals))
    for s in out:
        print(f"{s}: {len(out[s])} examples  {dict(Counter(r['meta']['kind'] for r in out[s]))}")


if __name__ == "__main__":
    main()
