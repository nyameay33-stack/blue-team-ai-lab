"""Turn a REAL lab capture (pcap) into one test example in the same format as the grouped public examples.

    py lab_pcap_window.py --pcap data/lab_capture.pcap --source 192.168.56.101 --label PortScan --out data/finetune/lab_real_test.jsonl

It builds flows (TCP/UDP connections) started by --source, describes them exactly like
make_window_dataset.py does (addresses hidden), and writes one example whose reference answer is the
attack you really ran. Needs:  py -m pip install scapy

Honest use: this is a real test from YOUR lab, reported separately from the public-dataset results.
"""
import argparse
import json
from collections import Counter

from scapy.all import IP, TCP, UDP, Raw, rdpcap

from make_public_dataset import PORTS, make_row


def build_flows(pcap, source, skip_ports):
    flows = {}
    for p in rdpcap(pcap):
        if IP not in p or not (TCP in p or UDP in p):
            continue
        l4 = p[TCP] if TCP in p else p[UDP]
        a, b = (p[IP].src, l4.sport), (p[IP].dst, l4.dport)
        key = tuple(sorted([a, b]))
        f = flows.get(key)
        if f is None:
            if p[IP].src != source:          # only connections started by the source we describe
                continue
            f = flows[key] = {"init": p[IP].src, "dst": p[IP].dst, "dport": l4.dport, "t0": float(p.time), "t1": float(p.time),
                              "fp": 0, "bp": 0, "fb": 0, "bb": 0, "syn": 0, "ack": 0, "psh": 0, "fin": 0, "rst": 0}
        f["t1"] = float(p.time)
        fwd = p[IP].src == f["init"]
        n = len(bytes(p[Raw].load)) if Raw in p else 0
        f["fp" if fwd else "bp"] += 1
        f["fb" if fwd else "bb"] += n
        if TCP in p:
            fl = int(p[TCP].flags)
            f["syn"] += bool(fl & 0x02); f["fin"] += bool(fl & 0x01); f["rst"] += bool(fl & 0x04)
            f["psh"] += bool(fl & 0x08); f["ack"] += bool(fl & 0x10)
    return [f for f in flows.values() if f["dport"] not in skip_ports]


def describe(fl):
    n = len(fl)
    ports = Counter(f["dport"] for f in fl)
    top, topn = ports.most_common(1)[0]
    zero = sum(1 for f in fl if f["fb"] + f["bb"] == 0)
    t0, t1 = min(f["t0"] for f in fl), max(f["t1"] for f in fl)
    s = lambda k: sum(f[k] for f in fl)
    return "\n".join([
        "Source: Traffic summary of ONE source address, its latest group of connections (addresses hidden, flow features only)",
        f"Connections (flows) in this group: {n}",
        f"Time covered: about {int((t1 - t0) // 60)} minute(s)",
        f"Different destination addresses: {len({f['dst'] for f in fl})}",
        f"Different destination ports: {len(ports)}",
        f"Most used destination port: {top} ({PORTS.get(top, 'other')}), {100 * topn / n:.0f}% of connections",
        f"Connections that carried no data: {100 * zero / n:.0f}%",
        f"Average connection length: {sum(f['t1'] - f['t0'] for f in fl) / n:.2f} s",
        f"Packets sent/received: {s('fp')}/{s('bp')}",
        f"Bytes sent/received: {s('fb')}/{s('bb')}",
        f"TCP flags per connection (average): SYN={s('syn') / n:.1f} ACK={s('ack') / n:.1f} PSH={s('psh') / n:.1f} "
        f"FIN={s('fin') / n:.1f} RST={s('rst') / n:.1f}"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcap", required=True)
    ap.add_argument("--source", required=True, help="IP address that started the connections (the attacker in the lab)")
    ap.add_argument("--label", default="PortScan", help="what you really did, using the dataset label names (PortScan, SSH-Patator, ...)")
    ap.add_argument("--skip-ports", default="1514", help="comma list of destination ports to leave out (1514 = the Wazuh agent's own traffic)")
    ap.add_argument("--chunk", type=int, default=50, help="connections per group (same as the training examples)")
    ap.add_argument("--min-flows", type=int, default=5)
    ap.add_argument("--out", default="data/finetune/lab_real_test.jsonl")
    ap.add_argument("--show", action="store_true", help="print the description")
    args = ap.parse_args()
    skip = {int(x) for x in args.skip_ports.split(",") if x}
    fl = build_flows(args.pcap, args.source, skip)
    if not fl:
        raise SystemExit("No connections from that source found.")
    fl.sort(key=lambda f: f["t0"])
    groups = [fl[i:i + args.chunk] for i in range(0, len(fl), args.chunk)]
    groups = [g for g in groups if len(g) >= args.min_flows]
    with open(args.out, "w", encoding="utf-8") as fh:
        for i, g in enumerate(groups):
            text = describe(g)
            if args.show and i == 0:
                print(text)
            row = make_row(text, args.label, f"lab|{args.pcap}|{args.source}|{i}")
            row["meta"]["source"] = "own-lab-real-capture"
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {args.out}: {len(groups)} real examples from {len(fl)} connections")

if __name__ == "__main__":
    main()
