# Builds the fine-tuning dataset: "security event in -> analyst answer out" (JSON).
#
# Usage:  py make_dataset.py        (needs data/wazuh_labeled.csv and model/my_ai.joblib from train.py)
#
# Three kinds of examples (see docs/DATASET.md):
#   real_window    one 10-minute window of my real Wazuh alerts
#   real_alert     one real alert type, with a written explanation
#   synthetic      attack scenarios my lab does not contain yet (flagged synthetic=true, to be replaced by real Kali tests)
import json, os, random, hashlib, joblib
import pandas as pd
from features import CATEGORIES, to_windows

random.seed(7)
SYSTEM = ("You are a blue team SOC assistant. Read the security event and answer with JSON only: "
          "verdict (normal, review or suspicious), category, severity (low, medium, high), summary, "
          "likely_cause, recommended_steps (a list) and needs_human_review. "
          "A human analyst reviews every answer and runs any step themselves.")

# What each Wazuh rule means and what an analyst should do. Written from Wazuh rule documentation and standard practice.
K = {
 "2901": ("package_change","low","normal","A package install was requested with dpkg/apt.","Routine administration, for example installing a tool.",
          ["Confirm it matches a change you made.","If you did not install anything, check /var/log/dpkg.log and who ran apt."]),
 "2902": ("package_change","low","normal","A new package was installed.","Routine administration, or a software install such as a monitoring tool.",
          ["Check the package name in the alert against what you intended to install.","If unexpected, review /var/log/apt/history.log and the user who ran it."]),
 "2904": ("package_change","low","normal","A package was left half configured.","An install was interrupted or a dependency step did not finish.",
          ["Run 'sudo dpkg --configure -a' to finish configuration.","Check /var/log/apt/term.log for the error."]),
 "5501": ("session","low","normal","A login session was opened (PAM).","Someone logged in or ran sudo, which opens a short session.",
          ["Check the user and the time match expected activity."]),
 "5502": ("session","low","normal","A login session was closed (PAM).","The normal end of a login or sudo session.",
          ["No action unless it follows suspicious activity."]),
 "5402": ("privilege_use","low","normal","A user ran a command as root with sudo.","Normal administration by an authorised user.",
          ["Check which user ran it and read the command in full_log.","Raise it only if the user or command is unexpected."]),
 "5403": ("privilege_use","low","review","A user ran sudo for the first time.","A new admin user, or a user starting to use privileges.",
          ["Confirm the user is allowed to use sudo.","Review /etc/sudoers and the sudo group membership."]),
 "5401": ("privilege_use","medium","review","A sudo attempt failed.","A mistyped password, or someone without permission trying to gain root.",
          ["Check the user and how many times it happened.","Repeated failures from one user need a conversation with that user."]),
 "5503": ("auth_failure","medium","review","A login failed (PAM).","A mistyped password, or password guessing.",
          ["Count failures per user and per source in the same window.","If many failures come from one source, block it and consider lockout or fail2ban."]),
 "2501": ("auth_failure","medium","review","The system logged an authentication failure.","A wrong password, or password guessing.",
          ["Check the target user and the source address in full_log.","Look for a success right after repeated failures."]),
 "5557": ("auth_failure","medium","review","A local password check failed (unix_chkpwd).","A wrong password for a local account, often on a console or su/sudo.",
          ["Check which user and which service asked for the check.","Repeated failures need a closer look."]),
 "5301": ("auth_failure","medium","review","A user typed the wrong password when switching user (su).","A mistake, or someone trying to become another user.",
          ["Check the users involved in full_log.","Confirm with the user if it was them."]),
 "5553": ("system_event","low","review","PAM reported a configuration problem.","A PAM module or config error, often right after setup changes.",
          ["Review recent changes in /etc/pam.d.","Check that logins still work for all intended users."]),
 "5715": ("auth_success","low","normal","An SSH login succeeded.","A remote login by a known user.",
          ["Check that the user and source address are expected.","Treat it with more suspicion if many failures came first."]),
 "502":  ("system_event","low","normal","The Wazuh server started.","A restart of the Wazuh manager, for example after an update or reboot.",
          ["Confirm the restart was planned."]),
 "503":  ("system_event","low","normal","A Wazuh agent started.","A restart of the agent or the machine.",
          ["Confirm the restart was planned."]),
 "501":  ("system_event","low","normal","A new Wazuh agent connected.","A machine was enrolled in Wazuh.",
          ["Confirm you enrolled this machine.","If you did not, remove the agent and investigate."]),
 "504":  ("system_event","low","review","A Wazuh agent disconnected.","A shutdown, a network drop, or someone stopping monitoring.",
          ["Check whether the machine is on and reachable.","An unplanned disconnect on an important host needs investigation."]),
 "506":  ("system_event","medium","review","A Wazuh agent stopped.","A planned stop, or someone switching off monitoring.",
          ["Confirm the stop was planned.","Check 'systemctl status wazuh-agent' and who stopped it."]),
 "40704":("system_event","medium","review","A systemd service exited with a failure.","A crashed or misconfigured service.",
          ["Run 'systemctl status <service>' and 'journalctl -u <service>'.","Fix the cause, then restart the service."]),
 "5901": ("account_change","high","review","A new group was added to the system.","An installer creating a service group, or someone creating access for later.",
          ["Check who created it in /var/log/auth.log.","Remove it if it is not expected."]),
 "5902": ("account_change","high","review","A new user was added to the system.","An installer creating a service account, or an attacker creating persistence.",
          ["Check who created it and when in /var/log/auth.log.","If unexpected, lock the account, review sudoers and look for other changes."]),
 "CIS":  ("config_assessment","low","normal","A CIS benchmark hardening check did not pass.","A default setting that is weaker than the CIS recommendation. This is a hardening gap, not an attack.",
          ["Read the check text and decide whether to apply the recommended setting.","Fix the higher severity checks first and re-scan to confirm."]),
}

def kb(rule_id, desc):
    if str(desc).lower().startswith("cis ") or str(rule_id) in ("19004","19007","19008","19009"):
        return K["CIS"]
    return K[str(rule_id)]

def answer(verdict, category, severity, summary, cause, steps, review):
    return json.dumps({"verdict": verdict, "category": category, "severity": severity, "summary": summary,
                       "likely_cause": cause, "recommended_steps": steps, "needs_human_review": review}, ensure_ascii=False)

def row(user, assistant, kind, split_key, synthetic=False):
    return {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user},
                         {"role": "assistant", "content": assistant}],
            "meta": {"kind": kind, "synthetic": synthetic, "key": split_key}}

def split_of(key):
    h = int(hashlib.md5(str(key).encode()).hexdigest(), 16) % 100
    return "test" if h < 15 else "val" if h < 25 else "train"

OWNER_NOTES = {("ubuntu-soc-server", "2026-11-21 08:10"):
               "I installed Suricata on this server in this window (confirmed by the lab owner)."}

def build_windows(df, win):
    saved = joblib.load("model/my_ai.joblib")
    win = win.copy()
    win["score"] = saved["model"].decision_function(win[CATEGORIES])
    win["unusual"] = saved["model"].predict(win[CATEGORIES]) == -1
    out = []
    for (agent, w), r in win.iterrows():
        sub = df[(df["agent.name"] == agent) & (df["time"].dt.floor("10min") == w)]
        counts = {c: int(r[c]) for c in CATEGORIES if r[c] > 0}
        top = sub.groupby(["rule.id", "rule.description"]).size().sort_values(ascending=False).head(4)
        top_txt = "; ".join(f"rule {i} {str(d)[:60]} x{n}" for (i, d), n in top.items())
        user = (f"Source: Wazuh\nAgent: {agent}\nWindow: {w:%Y-%m-%d %H:%M} (10 minutes)\nAlerts: {len(sub)}\n"
                f"By category: {', '.join(f'{c}={n}' for c, n in counts.items())}\nTop rules: {top_txt}\n"
                f"Max level: {int(sub['rule.level'].max())}\nBaseline model: {'unusual' if r['unusual'] else 'normal'} (score {r['score']:.2f})")
        note = OWNER_NOTES.get((agent, f"{w:%Y-%m-%d %H:%M}"))
        af, acct = counts.get("auth_failure", 0), counts.get("account_change", 0)
        main = max(counts, key=counts.get)
        if note:
            a = answer("normal", main, "low", f"{len(sub)} alerts, mostly {main}. Unusual for the baseline but explained.",
                       note, ["No action. Keep the change in the lab journal."], False)
        elif acct:
            a = answer("review", "account_change", "high", f"A new user or group was created ({acct} alert(s)) in a window of {len(sub)} alerts.",
                       "A service account created by an installer, or someone creating access.",
                       ["Check who created the account in /var/log/auth.log.", "Confirm it matches a change you made.", "If not, lock the account and review sudoers."], True)
        elif af >= 5:
            a = answer("review", "auth_failure", "medium", f"{af} failed logins in 10 minutes.",
                       "Mistyped passwords, or password guessing.",
                       ["Check whether the failures share one user or one source.", "Look for a success right after the failures.", "Confirm with the user if it was them."], True)
        elif r["unusual"]:
            a = answer("review", main, "low", f"{len(sub)} alerts, a burst of {main} that the baseline marks as unusual.",
                       f"Bulk {main} activity such as a scan, an install or a setup step.",
                       ["Check the lab journal for a change at this time.", "If nothing explains it, read the top rules in full_log."], True)
        else:
            a = answer("normal", main, "low", f"{len(sub)} alerts, mostly {main}. Within the usual pattern.",
                       "Routine system activity.", ["No action needed."], False)
        out.append(row(user, a, "real_window", f"{agent}|{w}"))
    return out

def build_alerts(df):
    out = []
    seen = set()
    for _, r in df.sort_values("rule.level", ascending=False).iterrows():
        key = (str(r["rule.id"]), r["agent.name"]) if kb(r["rule.id"], r["rule.description"]) is not K["CIS"] else ("CIS", r["agent.name"], seen.__len__() % 6)
        if key in seen: continue
        seen.add(key)
        cat, sev, verdict, meaning, cause, steps = kb(r["rule.id"], r["rule.description"])
        user = (f"Source: Wazuh\nAgent: {r['agent.name']}\nRule: {r['rule.id']} (level {r['rule.level']})\n"
                f"Description: {str(r['rule.description'])[:160]}")
        a = answer(verdict, cat, sev, meaning, cause, steps, verdict != "normal")
        out.append(row(user, a, "real_alert", f"alert|{key}"))
    return out


def suri_prompt(sensor, iface, ts, sig, sid, cat, sev, src, sport, dst, dport, proto, direction, note=None):
    """Prompt text for one Suricata alert, using the field names of the real eve.json alert."""
    lines = ["Source: Suricata", f"Sensor: {sensor} (interface {iface})", f"Time: {ts}",
             f"Signature: {sig} (sid {sid})", f"Category: {cat}", f"Severity: {sev}",
             f"From: {src}:{sport}", f"To: {dst}:{dport}", f"Protocol: {proto}", f"Direction: {direction}"]
    if note:
        lines.append(f"Note: {note}")
    return "\n".join(lines)

def build_suricata_real():
    """Real Suricata alerts from my lab. The scan alert is read from data/raw/scan_alert.json."""
    out, path = [], "data/raw/scan_alert.json"
    if os.path.exists(path):
        e = json.loads(open(path, encoding="utf-8").readline())
        a = e["alert"]
        user = suri_prompt("ubuntu-soc-server", e["in_iface"], e["timestamp"][:19].replace("T", " "), a["signature"],
                           a["signature_id"], a["category"], a["severity"], e["src_ip"], e["src_port"], e["dest_ip"],
                           e["dest_port"], e["proto"], e["direction"],
                           "192.168.56.101 is the lab Kali VM (kali-soc-agent).")
        ans = answer("suspicious", "network_scan", "medium",
                     "The lab Kali VM sent a burst of TCP SYN packets to many ports on the Ubuntu server, which is what a port scan looks like.",
                     "A port scan, most likely my planned nmap test from Kali.",
                     ["Check that this matches a planned test from the Kali VM.",
                      "If it was not planned, isolate the Kali VM and look for follow-up logins on the Ubuntu server.",
                      "Review which ports are open (22 and 443 here) and close what is not needed."], True)
        out.append(row(user, ans, "real_suricata", "suricata|syn_scan_kali"))
    user = suri_prompt("ubuntu-soc-server", "enp0s8", "2026-11-29 04:47:38", "ET INFO Possible Kali Linux hostname in DHCP Request Packet",
                       "unknown", "unknown", "unknown", "0.0.0.0", "unknown", "unknown", "unknown", "UDP", "unknown",
                       "Seen when the lab Kali VM started and asked for an IP address.")
    ans = answer("normal", "network_info", "low",
                 "The lab Kali VM announced its hostname while requesting an IP address.",
                 "Normal start-up behaviour of my own Kali VM. The rule is informational.",
                 ["No action needed.", "Note: on a production network a Kali hostname would be worth a look."], False)
    out.append(row(user, ans, "real_suricata", "suricata|dhcp_kali_benign"))
    return out

def scenario(i):
    ip = f"10.0.2.{random.randint(10, 60)}"; host = random.choice(["ubuntu-soc-server", "web-lab-01", "db-lab-01"])
    usr = random.choice(["root", "admin", "ubuntu", "test", "oracle"]); n = random.randint(25, 80)
    ports = random.randint(40, 900)
    S = []
    S.append((f"Source: Wazuh\nAgent: {host}\nWindow: 10 minutes\nBy category: auth_failure={n}, auth_success=1, session=2\n"
              f"Top rules: rule 5503 PAM: User login failed x{n}; rule 5715 sshd: authentication success x1\nSource address: {ip}\nTarget user: {usr}\nSuccess came AFTER the failures.",
              answer("suspicious","auth_failure","high",f"{n} failed SSH logins for '{usr}' from {ip}, then a successful login.",
                     "Password guessing (brute force) that succeeded.",
                     [f"Block {ip} at the firewall now.",f"Disable or reset the password for '{usr}' and end its sessions.","Review what that session ran after login.","Turn on SSH key login and fail2ban."],True),"ssh_bruteforce_success"))
    S.append((f"Source: Wazuh\nAgent: {host}\nWindow: 10 minutes\nBy category: auth_failure={n}\nTop rules: rule 5503 PAM: User login failed x{n}\nSource address: {ip}\nTarget user: {usr}\nNo success.",
              answer("suspicious","auth_failure","medium",f"{n} failed logins for '{usr}' from one source, {ip}, with no success.",
                     "Password guessing that has not succeeded so far.",
                     [f"Block {ip} or rate-limit SSH.","Check that '{u}' really needs remote login.".format(u=usr),"Enable fail2ban or an account lockout policy."],True),"ssh_bruteforce_fail"))
    src = f"192.168.56.{random.randint(100, 200)}"
    S.append((suri_prompt(host, "enp0s8", f"2026-11-{random.randint(20,29)} {random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}",
                          "LAB Possible SYN port scan", 1000001, "Attempted Information Leak", 2, src, random.randint(32768, 60999),
                          "192.168.56.10", ports, "TCP", "to_server"),
              answer("suspicious","network_scan","medium",f"{src} sent a burst of SYN packets to many ports, which looks like a port scan.",
                     "Network reconnaissance, possibly your own Kali test.",
                     [f"Check whether {src} is one of your test machines.","If not, block it and look for follow-up logins.","Review which ports are open and close what is not needed."],True),"port_scan"))
    S.append((f"Source: Wazuh\nAgent: {host}\nWindow: 10 minutes\nBy category: account_change=2, privilege_use=3, session=4\nTop rules: rule 5902 New user added to the system x1; rule 5901 New group added x1; rule 5402 Successful sudo to ROOT x3\nThe new user ran sudo within 2 minutes.",
              answer("suspicious","account_change","high","A new user was created and used sudo within minutes.",
                     "Persistence: an attacker or insider creating a privileged account.",
                     ["Identify who created the account in /var/log/auth.log.","Lock the new account and end its sessions.","Review sudoers, SSH keys and cron jobs for other changes.","Treat the host as compromised until reviewed."],True),"new_user_sudo"))
    S.append((f"Source: Wazuh\nAgent: {host}\nWindow: 10 minutes\nBy category: system_event=3, auth_failure=1\nTop rules: rule 506 Wazuh agent stopped x1; rule 504 Wazuh agent disconnected x1; rule 40704 Systemd service exited x1\nNo planned maintenance recorded.",
              answer("review","system_event","high","The monitoring agent stopped and disconnected with no planned maintenance.",
                     "A crash, a network problem, or someone switching off monitoring to hide activity.",
                     ["Check that the host is on and reachable.","Look at 'systemctl status wazuh-agent' and the auth log for who stopped it.","Restart the agent and review the gap in logs."],True),"agent_stopped"))
    S.append((f"Source: Wazuh\nAgent: {host}\nWindow: 10 minutes\nBy category: privilege_use={random.randint(4,9)}\nTop rules: rule 5401 Failed attempt to run sudo\nUser: {usr}",
              answer("review","privilege_use","medium","Repeated failed sudo attempts by one user.",
                     "A user without permission trying to gain root, or a forgotten password.",
                     ["Check that the user is allowed to use sudo.","Talk to the user.","Review what the user did before and after."],True),"sudo_failures"))
    S.append((f"Source: Wazuh\nAgent: {host}\nWindow: 10 minutes\nBy category: package_change={random.randint(80,260)}\nTop rules: rule 2902 New dpkg installed; rule 2901 New dpkg requested to install\nMax level: 7",
              answer("normal","package_change","low","A burst of package installs.","A software install or system update.",
                     ["Confirm it matches a change you made.","Note it in the lab journal."],False),"package_burst_benign"))
    return S

def main():
    df = pd.read_csv("data/wazuh_labeled.csv"); df["time"] = pd.to_datetime(df["time"])
    rows = build_windows(df, to_windows(df)) + build_alerts(df) + build_suricata_real()
    for i in range(12):
        for user, a, kind in scenario(i):
            rows.append(row(user, a, kind, f"syn|{kind}|{i}", synthetic=True))
    splits = {"train": [], "val": [], "test": []}
    for r in rows:
        s = split_of(r["meta"]["key"]); splits[s].append(r)
    for s, items in splits.items():
        with open(f"data/finetune/{s}.jsonl", "w", encoding="utf-8") as f:
            for r in items: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("examples:", {s: len(v) for s, v in splits.items()}, "total", len(rows))
    for s, items in splits.items():
        k = pd.Series([f"{r['meta']['kind']}{'*' if r['meta']['synthetic'] else ''}" for r in items]).value_counts().to_dict()
        print(f"  {s}: {k}")

main()
