"""Turn the public CIC-IDS2017 labeled flows into training examples for the one model.

    py make_public_dataset.py --src "C:\\Users\\WelCome\\Downloads\\MachineLearningCSV.md5"

Reads every *.csv in --src (the MachineLearningCSV files, one per day) without loading
them all into memory. Each network flow becomes one example: the question is the flow
described in plain text (label hidden), the answer is the same JSON format the model
already uses (verdict, category, severity, summary, likely_cause, recommended_steps,
needs_human_review). The verdict and category come from the dataset's own label.
Writes data/finetune/public_train.jsonl, public_val.jsonl, public_test.jsonl (gitignored).

Honest notes:
- Flows that sit next to each other in a file are near-copies (one attack makes thousands).
  So the split is made in blocks of rows, not row by row, to stop test flows from having
  twins in training. This still scores easier than a brand-new network.
- This file has features only, no IP addresses or timestamps.
- Dataset: Sharafaldin, Habibi Lashkari, Ghorbani. "Toward Generating a New Intrusion
  Detection Dataset and Intrusion Traffic Characterization", ICISSP 2018. Canadian
  Institute for Cybersecurity, University of New Brunswick. Free for research, cite it.
"""
import argparse
import csv
import glob
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

SYSTEM = ("You are a blue team SOC assistant. Read the security event and answer with JSON only: "
          "verdict (normal, review or suspicious), category, severity (low, medium, high), summary, "
          "likely_cause, recommended_steps (a list) and needs_human_review. "
          "A human analyst reviews every answer and runs any step themselves.")

PORTS = {20: "ftp-data", 21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 80: "http", 110: "pop3",
         123: "ntp", 135: "msrpc", 139: "netbios", 143: "imap", 389: "ldap", 443: "https", 445: "smb",
         993: "imaps", 1433: "mssql", 3306: "mysql", 3389: "rdp", 8080: "http-alt"}

# dataset label -> (kind, category, verdict, severity, summary, likely_cause, steps)
INFO = {
 "BENIGN": ("benign", "normal_traffic", "normal", "low",
            "Ordinary traffic. The flow looks like a normal connection.",
            "Everyday use such as browsing, DNS, updates or file access.",
            ["No action needed.", "Keep it as part of the baseline of normal traffic."]),
 "PortScan": ("port_scan", "port_scan", "suspicious", "medium",
              "Very short flows with almost no data, probably a scan probing many ports.",
              "Someone mapping which ports are open, usually the first step before an attack.",
              ["Find the source address in the firewall or Suricata logs and check if it is one of your own test machines.",
               "If it is not, block the source.", "Close ports and services that are not needed."]),
 "DDoS": ("ddos", "dos", "suspicious", "high",
          "Flow pattern of a denial of service flood, probably part of a distributed attack (one flow cannot show how many sources there are).",
          "Many machines sending traffic at one target to make it unavailable.",
          ["Check which service is being hit and whether it is still responding.", "Rate-limit or block the sources at the firewall or with your provider.",
           "Keep the logs for the incident report."]),
 "DoS Hulk": ("dos_hulk", "dos", "suspicious", "high",
              "Flow pattern of the HULK web flood: many unique HTTP requests that load a web server.",
              "A denial of service tool sending a heavy stream of HTTP requests.",
              ["Check web server load and the access log for repeated requests from one source.", "Rate-limit or block the source.", "Consider a web application firewall."]),
 "DoS GoldenEye": ("dos_goldeneye", "dos", "suspicious", "high",
                   "Flow pattern of the GoldenEye HTTP flood that keeps connections busy.",
                   "A denial of service tool opening many HTTP connections.",
                   ["Check web server connections and the access log.", "Rate-limit or block the source.", "Tune connection limits on the web server."]),
 "DoS slowloris": ("dos_slowloris", "dos", "suspicious", "medium",
                   "Slow, long connections that send tiny pieces of requests, the pattern of Slowloris.",
                   "A tool holding many half-finished HTTP connections open to use up the web server.",
                   ["Check for many long-lived connections from one source.", "Lower connection timeouts and limit connections per address.", "Block the source."]),
 "DoS Slowhttptest": ("dos_slowhttptest", "dos", "suspicious", "medium",
                      "Slow HTTP attack pattern: long connections with very little data.",
                      "A slow-request denial of service test tool.",
                      ["Check for many long-lived connections from one source.", "Lower connection timeouts and limit connections per address.", "Block the source."]),
 "FTP-Patator": ("ftp_bruteforce", "brute_force", "suspicious", "high",
                 "Repeated short connections to the FTP service, the pattern of password guessing.",
                 "A tool trying many passwords against FTP.",
                 ["Check the FTP log for many failed logins from one source.", "Block the source and enable lockout or fail2ban.", "Disable FTP if it is not needed, or use SFTP with keys."]),
 "SSH-Patator": ("ssh_bruteforce", "brute_force", "suspicious", "high",
                 "Repeated short connections to SSH, the pattern of password guessing.",
                 "A tool trying many passwords against SSH.",
                 ["Check /var/log/auth.log for many failed logins from one source.", "Block the source and enable fail2ban.", "Turn on SSH key login and turn off password login."]),
 "Bot": ("botnet", "botnet", "suspicious", "high",
         "Regular, small, beacon-like flows that look like a machine calling home to a control server.",
         "A computer infected with bot malware talking to its operator.",
         ["Isolate the machine from the network.", "Find the destination address and block it.", "Scan the machine and plan a clean reinstall if infected."]),
 "Infiltration": ("infiltration", "infiltration", "suspicious", "high",
                  "Flow linked to an internal machine that was compromised and then used to scan or move inside the network.",
                  "Malware or a compromised host working from inside the network.",
                  ["Isolate the machine.", "Check what it connected to and what data left.", "Reset the account passwords used on it."]),
 "Heartbleed": ("heartbleed", "exploit", "suspicious", "high",
                "Long TLS flow with large replies, the pattern of a Heartbleed attack on OpenSSL.",
                "An attacker reading server memory through a vulnerable OpenSSL version.",
                ["Check the OpenSSL version and patch it.", "Replace the server certificate and keys.", "Reset passwords that may have leaked."]),
 "Web Attack Brute Force": ("web_bruteforce", "web_attack", "suspicious", "high",
                            "Repeated HTTP requests to a web login, the pattern of password guessing.",
                            "A tool guessing passwords on a web application.",
                            ["Check the web access log for many POST requests to the login page from one source.", "Add lockout or a CAPTCHA to the login.", "Block the source."]),
 "Web Attack XSS": ("web_xss", "web_attack", "suspicious", "medium",
                    "HTTP flow consistent with a cross-site scripting attempt against a web application.",
                    "Someone sending script code through a web form or URL.",
                    ["Check the web access log for script tags in requests.", "Validate and encode input in the application.", "Add a web application firewall rule."]),
 "Web Attack Sql Injection": ("web_sqli", "web_attack", "suspicious", "high",
                              "HTTP flow consistent with an SQL injection attempt against a web application.",
                              "Someone sending database commands through a web form or URL.",
                              ["Check the web access log and database log for odd queries.", "Use parameterized queries in the application.", "Review whether any data was read, and block the source."]),
}


def norm_label(raw):
    t = raw.strip()
    if t.startswith("Web Attack"):
        low = t.lower()
        return ("Web Attack Brute Force" if "brute" in low else "Web Attack XSS" if "xss" in low
                else "Web Attack Sql Injection")
    return t


def num(row, idx, name, default=0.0):
    i = idx.get(name)
    if i is None or i >= len(row):
        return default
    try:
        v = float(row[i])
    except ValueError:
        return default
    return default if (math.isnan(v) or math.isinf(v)) else v


def describe(row, idx):
    port = int(num(row, idx, "Destination Port"))
    dur = num(row, idx, "Flow Duration") / 1e6
    fp, bp = int(num(row, idx, "Total Fwd Packets")), int(num(row, idx, "Total Backward Packets"))
    fb, bb = int(num(row, idx, "Total Length of Fwd Packets")), int(num(row, idx, "Total Length of Bwd Packets"))
    lines = ["Source: Network flow summary (flow features, no payload)",
             f"Destination port: {port} ({PORTS.get(port, 'other')})",
             f"Duration: {dur:.3f} s",
             f"Packets forward/backward: {fp}/{bp}",
             f"Bytes forward/backward: {fb}/{bb}",
             f"Mean packet size forward/backward: {num(row, idx, 'Fwd Packet Length Mean'):.0f}/{num(row, idx, 'Bwd Packet Length Mean'):.0f}",
             f"Rate: {num(row, idx, 'Flow Packets/s'):.1f} packets/s, {num(row, idx, 'Flow Bytes/s'):.0f} bytes/s",
             f"Mean time between packets: {num(row, idx, 'Flow IAT Mean') / 1000:.1f} ms",
             f"TCP flags counted: SYN={int(num(row, idx, 'SYN Flag Count'))} ACK={int(num(row, idx, 'ACK Flag Count'))} "
             f"PSH={int(num(row, idx, 'PSH Flag Count'))} FIN={int(num(row, idx, 'FIN Flag Count'))} RST={int(num(row, idx, 'RST Flag Count'))}",
             f"Initial TCP window forward/backward: {int(num(row, idx, 'Init_Win_bytes_forward'))}/{int(num(row, idx, 'Init_Win_bytes_backward'))}"]
    return "\n".join(lines)


def make_row(user, label, key):
    kind, cat, verdict, sev, summary, cause, steps = INFO[label]
    ans = json.dumps({"verdict": verdict, "category": cat, "severity": sev, "summary": summary,
                      "likely_cause": cause, "recommended_steps": steps,
                      "needs_human_review": verdict != "normal"}, ensure_ascii=False)
    return {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user},
                         {"role": "assistant", "content": ans}],
            "meta": {"kind": kind, "synthetic": False, "key": key, "source": "CIC-IDS2017"}}


def split_of(file, block):
    h = int(hashlib.md5(f"{file}|{block}".encode()).hexdigest(), 16) % 100
    return "test" if h < 20 else "val" if h < 30 else "train"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="folder with the CIC-IDS2017 MachineLearningCSV *.csv files")
    ap.add_argument("--per-class", type=int, default=80, help="max training examples per label")
    ap.add_argument("--benign-train", type=int, default=600, help="max normal-traffic training examples (more than attacks, on purpose)")
    ap.add_argument("--block", type=int, default=100, help="rows per block when splitting")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    random.seed(args.seed)

    files = sorted(glob.glob(str(Path(args.src) / "*.csv")))
    if not files:
        raise SystemExit(f"No .csv files found in {args.src}")
    caps = {"train": args.per_class, "val": max(5, args.per_class // 8), "test": max(10, args.per_class // 3)}
    benign_caps = {"train": args.benign_train, "val": args.benign_train // 8, "test": args.benign_train // 2}
    def cap_of(split, label):
        return benign_caps[split] if label == "BENIGN" else caps[split]
    keep = defaultdict(list)        # (split, label) -> reservoir of (key, text)
    seen = Counter()
    totals = Counter()
    for f in files:
        name = Path(f).name
        with open(f, encoding="latin-1", newline="") as fh:
            rd = csv.reader(fh)
            header = [h.strip() for h in next(rd)]
            idx = {h: i for i, h in enumerate(header)}
            for n, row in enumerate(rd):
                if not row:
                    continue
                label = norm_label(row[-1])
                if label not in INFO:
                    continue
                totals[label] += 1
                s = split_of(name, n // args.block)
                k = (s, label)
                seen[k] += 1
                res = keep[k]
                item = (f"{name}#{n}", row)
                if len(res) < cap_of(s, label):
                    res.append(item)
                else:
                    j = random.randrange(seen[k])
                    if j < cap_of(s, label):
                        res[j] = item
        print(f"read {name}")
        # rows are kept raw until the file's header index is needed: store describe() text now
        for k, res in keep.items():
            for i, (key, row) in enumerate(res):
                if isinstance(row, list):
                    res[i] = (key, describe(row, idx)) if key.startswith(name + "#") else (key, row)

    out = {"train": [], "val": [], "test": []}
    for (s, label), res in keep.items():
        for key, text in res:
            out[s].append(make_row(text, label, key))
    for s in out:
        random.shuffle(out[s])
        with open(f"data/finetune/public_{s}.jsonl", "w", encoding="utf-8") as fh:
            for r in out[s]:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("\nflows in the files:", dict(totals))
    for s in out:
        c = Counter(r["meta"]["kind"] for r in out[s])
        print(f"{s}: {len(out[s])} examples  {dict(c)}")


if __name__ == "__main__":
    main()
