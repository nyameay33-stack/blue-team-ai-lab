"""wazuh_feed_watcher.py - pulls new Wazuh alerts from the Ubuntu manager VM over SSH,
signs them, and feeds them to Adwoa, same as feed_watcher.py does for Suricata.

ONE-TIME SETUP NEEDED BEFORE THIS WILL RUN (do this yourself - I never handle your
passwords):

1. On the Windows laptop, generate a dedicated key for this one purpose (don't reuse
   a personal key):
       ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\wazuh_pull" -N '""'
   This makes wazuh_pull (private) and wazuh_pull.pub (public).

2. Copy the public key's content (wazuh_pull.pub) onto the VM, into
   ~/.ssh/authorized_keys for the account you SSH in as. Easiest one-time way, typing
   your VM password that one last time:
       type "$env:USERPROFILE\.ssh\wazuh_pull.pub" | ssh youruser@192.168.56.10 "cat >> ~/.ssh/authorized_keys"
   After this, `ssh -i wazuh_pull youruser@192.168.56.10` should connect with no
   password prompt at all.

3. Check whether alerts.json is readable without sudo yet:
       ssh -i "$env:USERPROFILE\.ssh\wazuh_pull" youruser@192.168.56.10 "head -c 1 /var/ossec/logs/alerts/alerts.json"
   If that prints something instead of "Permission denied", you're fine as-is. If it's
   still Permission denied, the cleanest fix (on the VM, one time) is usually adding
   your user to the `wazuh` group:
       sudo usermod -aG wazuh youruser   # then log out/in once for it to take effect
   This script does NOT attempt sudo itself - an unattended loop prompting for a sudo
   password every 2 minutes isn't workable, so the file needs to be readable by the
   plain SSH login directly.

4. Fill in VM_USER below (and VM_HOST/ALERTS_PATH if yours differ), then run it:
       py wazuh_feed_watcher.py
"""
import argparse
import hashlib
import hmac
import json
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
SIGNING_KEY_FILE = HERE / "feed_signing.key"
PORT_FILE = HERE / ".port"
STATE_FILE = HERE / "wazuh_watcher_state.json"
WINDOW_SECONDS = 180  # staggered from Suricata's 120s so the two watchers rarely post at the same instant

VM_HOST = "192.168.56.10"          # ubuntu-soc-server, per docs/LAB_SETUP.md
VM_USER = "kwaku-oteng"            # confirmed working over the dedicated SSH key, 2026-12-03
SSH_KEY = str(Path.home() / ".ssh" / "wazuh_pull")
ALERTS_PATH = "/var/ossec/logs/alerts/alerts.json"


def ssh_run(remote_cmd: str) -> str:
    result = subprocess.run(
        ["ssh", "-i", SSH_KEY, "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
         f"{VM_USER}@{VM_HOST}", remote_cmd],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ssh failed: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def load_key() -> bytes:
    if not SIGNING_KEY_FILE.exists():
        raise SystemExit(f"{SIGNING_KEY_FILE} not found - start Adwoa (run.bat) at least once first.")
    return bytes.fromhex(SIGNING_KEY_FILE.read_text().strip())


def current_adwoa_url() -> str:
    if not PORT_FILE.exists():
        raise SystemExit(f"{PORT_FILE} not found - Adwoa needs to be running.")
    return f"http://127.0.0.1:{PORT_FILE.read_text().strip()}"


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"offset": 0}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state))


def read_new_alerts(offset: int) -> tuple[list[dict], int]:
    size_str = ssh_run(f"stat -c %s {ALERTS_PATH} 2>/dev/null || echo 0").strip()
    size = int(size_str) if size_str.isdigit() else 0
    if size < offset:
        offset = 0  # file rotated/truncated - start over
    if size == offset:
        return [], offset
    raw = ssh_run(f"tail -c +{offset + 1} {ALERTS_PATH}")
    alerts = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            alerts.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return alerts, size


def summarize(alerts: list[dict], window_start: datetime, window_end: datetime) -> str:
    agents = Counter(a.get("agent", {}).get("name", "unknown") for a in alerts)
    agent = agents.most_common(1)[0][0] if agents else "unknown"
    rules = Counter(
        (a.get("rule", {}).get("id", "?"), a.get("rule", {}).get("description", "unknown"))
        for a in alerts
    )
    top_rules = ", ".join(f"rule {rid} {desc} x{n}" for (rid, desc), n in rules.most_common(5))
    minutes = max(1, round((window_end - window_start).total_seconds() / 60))
    return (
        f"Source: Wazuh\n"
        f"Agent: {agent}\n"
        f"Window: {window_start:%Y-%m-%d %H:%M} ({minutes} minutes)\n"
        f"Alerts: {len(alerts)}\n"
        f"Top rules: {top_rules}"
    )


def post_feed(url: str, source: str, events: list[str], key: bytes) -> dict:
    body = json.dumps({"source": source, "events": events}).encode()
    signature = hmac.new(key, body, hashlib.sha256).hexdigest()
    resp = requests.post(
        f"{url}/feed",
        data=body,
        headers={"Content-Type": "application/json", "X-Signature": signature},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=int, default=WINDOW_SECONDS)
    args = ap.parse_args()

    if VM_USER == "CHANGE_ME":
        raise SystemExit("Edit wazuh_feed_watcher.py and set VM_USER to your SSH username on the VM first.")

    key = load_key()
    state = load_state()
    print(f"[wazuh_watcher] Pulling {ALERTS_PATH} from {VM_USER}@{VM_HOST}, batching every {args.window}s.")

    while True:
        window_start = datetime.now(timezone.utc)
        time.sleep(args.window)
        window_end = datetime.now(timezone.utc)

        try:
            alerts, new_offset = read_new_alerts(state["offset"])
        except Exception as e:
            print(f"[wazuh_watcher] {window_end:%H:%M:%S} - couldn't reach the VM ({e}); will retry next window.")
            continue

        state["offset"] = new_offset
        save_state(state)

        if not alerts:
            print(f"[wazuh_watcher] {window_end:%H:%M:%S} - no new alerts this window.")
            continue

        summary = summarize(alerts, window_start, window_end)
        try:
            url = current_adwoa_url()
            result = post_feed(url, "wazuh", [summary], key)
            verdicts = [r["verdict"].get("verdict", "?") for r in result.get("results", [])]
            print(f"[wazuh_watcher] {window_end:%H:%M:%S} - sent {len(alerts)} alerts, Adwoa says: {verdicts}")
        except Exception as e:
            print(f"[wazuh_watcher] {window_end:%H:%M:%S} - couldn't reach Adwoa ({e}); will retry next window.")


if __name__ == "__main__":
    main()
