"""feed_watcher.py - tails Suricata's eve.json and feeds Adwoa live, signed, verdicts.

What this does, in order:
  1. Watches eve.json for new lines (remembers its position in feed_watcher_state.json,
     so restarting this script doesn't resend everything from the start of time).
  2. Every WINDOW_SECONDS, bundles up whatever new alert-type events showed up into one
     summary - same "Source: ... / Window: ... / Alerts: N / Top signatures: ..." shape
     Adwoa was actually trained on, not raw one-line-per-alert noise.
  3. Signs that summary with the key in feed_signing.key (HMAC-SHA256 over the exact
     request body) and POSTs it to Adwoa's /feed endpoint.
  4. Adwoa checks the signature BEFORE looking at the content at all. If this script's
     key doesn't match Adwoa's key, she throws the batch away - no verdict, no
     exception made for "but it looks like a log." That's the whole point: a log file
     is something anyone on the network could potentially write to, so the log content
     itself is never treated as trusted instructions. Only the signature is.

Run it (after Adwoa is already running once, so feed_signing.key and .port exist):
    py feed_watcher.py
or with a non-default eve.json path:
    py feed_watcher.py --eve "D:\\somewhere\\eve.json"
"""
import argparse
import hashlib
import hmac
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
DEFAULT_EVE_PATH = Path(r"C:\Program Files\Suricata\log\eve.json")
SIGNING_KEY_FILE = HERE / "feed_signing.key"
PORT_FILE = HERE / ".port"
STATE_FILE = HERE / "feed_watcher_state.json"
WINDOW_SECONDS = 120


def wait_for_file(path: Path, what: str) -> None:
    if path.exists():
        return
    print(f"[feed_watcher] Waiting for {what} ({path}) - start Adwoa (run.bat) first if you haven't.")
    while not path.exists():
        time.sleep(2)
    print(f"[feed_watcher] Found {what}.")


def load_key() -> bytes:
    wait_for_file(SIGNING_KEY_FILE, "the signing key")
    return bytes.fromhex(SIGNING_KEY_FILE.read_text().strip())


def current_adwoa_url() -> str:
    wait_for_file(PORT_FILE, "Adwoa's port file")
    port = PORT_FILE.read_text().strip()
    return f"http://127.0.0.1:{port}"


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"offset": 0}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state))


def read_new_alerts(eve_path: Path, offset: int) -> tuple[list[dict], int]:
    """Reads whatever is new since `offset`, returns (alert events, new offset).
    If the file shrank (Suricata restarted and rotated the log), starts over from 0.
    """
    if not eve_path.exists():
        return [], offset
    size = eve_path.stat().st_size
    if size < offset:
        offset = 0
    alerts = []
    with open(eve_path, "r", encoding="utf-8", errors="ignore") as f:
        f.seek(offset)
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("event_type") == "alert":
                alerts.append(ev)
        new_offset = f.tell()
    return alerts, new_offset


def summarize(alerts: list[dict], window_start: datetime, window_end: datetime) -> str:
    sigs = Counter(a.get("alert", {}).get("signature", "unknown") for a in alerts)
    src_ips = Counter(a.get("src_ip", "unknown") for a in alerts)
    top_sigs = ", ".join(f"{sig} x{n}" for sig, n in sigs.most_common(5))
    top_srcs = ", ".join(f"{ip} x{n}" for ip, n in src_ips.most_common(5))
    minutes = max(1, round((window_end - window_start).total_seconds() / 60))
    return (
        f"Source: Suricata\n"
        f"Window: {window_start:%Y-%m-%d %H:%M} ({minutes} minutes)\n"
        f"Alerts: {len(alerts)}\n"
        f"Top signatures: {top_sigs}\n"
        f"Top source addresses: {top_srcs}"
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
    ap.add_argument("--eve", default=str(DEFAULT_EVE_PATH), help="Path to Suricata's eve.json")
    ap.add_argument("--window", type=int, default=WINDOW_SECONDS, help="Seconds per batch")
    args = ap.parse_args()
    eve_path = Path(args.eve)

    key = load_key()
    state = load_state()
    print(f"[feed_watcher] Watching {eve_path}, batching every {args.window}s. Ctrl+C to stop.")

    while True:
        window_start = datetime.now(timezone.utc)
        time.sleep(args.window)
        window_end = datetime.now(timezone.utc)

        alerts, new_offset = read_new_alerts(eve_path, state["offset"])
        state["offset"] = new_offset
        save_state(state)

        if not alerts:
            print(f"[feed_watcher] {window_end:%H:%M:%S} - no new alerts this window.")
            continue

        summary = summarize(alerts, window_start, window_end)
        try:
            url = current_adwoa_url()
            result = post_feed(url, "suricata", [summary], key)
            verdicts = [r["verdict"].get("verdict", "?") for r in result.get("results", [])]
            print(f"[feed_watcher] {window_end:%H:%M:%S} - sent {len(alerts)} alerts, Adwoa says: {verdicts}")
        except Exception as e:
            print(f"[feed_watcher] {window_end:%H:%M:%S} - couldn't reach Adwoa ({e}); will retry next window.")


if __name__ == "__main__":
    main()
