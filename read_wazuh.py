# Stage 3: read Wazuh alerts.json and turn it into a table (CSV) we can label and train on.
# Usage:  py read_wazuh.py                      (reads data/raw/alerts.json, or the sample if missing)
#         py read_wazuh.py path\to\alerts.json
import csv, json, os, sys
from collections import Counter

def pick(alert):
    rule = alert.get("rule", {})
    mitre = rule.get("mitre", {})
    data = alert.get("data", {})
    return {
        "timestamp": alert.get("timestamp", ""),
        "rule_id": rule.get("id", ""),
        "rule_level": rule.get("level", ""),
        "rule_description": rule.get("description", ""),
        "groups": "|".join(rule.get("groups", [])),
        "mitre_ids": "|".join(mitre.get("id", [])),
        "mitre_tactics": "|".join(mitre.get("tactic", [])),
        "agent": alert.get("agent", {}).get("name", ""),
        "src_user": data.get("srcuser", ""),
        "dst_user": data.get("dstuser", ""),
        "src_ip": data.get("srcip", ""),
        "command": data.get("command", ""),
        "full_log": alert.get("full_log", ""),
        "label": "",   # YOU fill this in later, e.g. normal / brute_force / port_scan
    }

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/alerts.json"
    if not os.path.exists(path):
        path = "data/raw/sample_alerts.json"
        print("alerts.json not found, using the sample file instead.")
    rows, bad = [], 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(pick(json.loads(line)))
            except json.JSONDecodeError:
                bad += 1
    out = "data/wazuh_alerts.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Read {len(rows)} alerts ({bad} unreadable lines). Saved to {out}\n")
    print("Most common rules:")
    for (rid, desc), n in Counter((r["rule_id"], r["rule_description"]) for r in rows).most_common(10):
        print(f"  {n:>4}  rule {rid}: {desc}")
    print("\nAlerts by level:")
    for lvl, n in sorted(Counter(r["rule_level"] for r in rows).items()):
        print(f"  level {lvl}: {n}")

main()
