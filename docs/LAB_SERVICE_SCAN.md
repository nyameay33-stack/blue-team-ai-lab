# Lab test: a real service/OS detection scan (`nmap -sV -A`)

29 Nov 2026. Only facts I checked myself on my own lab are listed here.

## What I did
From my own Kali VM (`192.168.56.101`) I ran a deeper nmap scan against my own Ubuntu server (`192.168.56.10`): `nmap -sV -A 192.168.56.10`. No other machine was touched.

## 1. What nmap found and did
- Open ports: **22/tcp (OpenSSH 9.6p1 Ubuntu)** and **443/tcp (ssl/https)**.
- On port 443 it sent real HTTP requests (a fake 404 and a GET) and read the real responses: `401 Unauthorized`, a redirect to `/app/login?`, and a header `osd-name: ubuntu-soc-server`. That header is a strong hint this is the **Wazuh dashboard** (built on OpenSearch Dashboards, "OSD").
- It also ran OS fingerprinting (TCP/IP stack quirks) and a traceroute. Scan took 58.97 s.
- **Key finding:** `-sV -A` does not go straight to the 2 open ports. It first runs a fast SYN scan of about 1,000 ports (same as the earlier plain port scan), *then* does the deeper probing only on the ports it found open. The capture had **1,181 connections total** for a scan of just 2 real services — almost all of it is the same "many ports, no data" shape as the earlier plain scan, with the deeper probing a small fraction buried inside it.

## 2. What Suricata and Wazuh said
Alerts from `192.168.56.101` (counts over the whole log):

| Alerts | Signature |
|---|---|
| 102 | SURICATA ICMPv4 unknown code |
| 27 | ET SCAN Potential SSH Scan OUTBOUND |
| 15 | ET SCAN NMAP OS Detection Probe |
| 12 | GPL ICMP PING *NIX |
| 11 | LAB Possible SYN port scan (my own rule) |
| 5 each | ET SCAN Suspicious inbound to PostgreSQL, Oracle SQL, mySQL, MSSQL; ET SCAN Potential VNC Scan |

Worth noting: **Suricata itself classified a large share of this scan as "SSH Scan" (27 alerts)**, the same confusion the AI made in its own answers below. nmap's OS-detection sending many repeated probes to the one open SSH port genuinely looks like an SSH scan to a rule-based detector too, not only to my model. The 102 "ICMPv4 unknown code" alerts are nmap's non-standard ICMP probes used for OS fingerprinting. My own SYN-scan rule still fired 11 times, confirming the initial full port scan nmap runs before the deeper probing (section 1).

Wazuh is configured to ingest Suricata's `eve.json` alerts directly, so the same alerts (signature, ports, timestamps) appear in Wazuh's own alert log — Wazuh saw this scan through that integration rather than a separate detection of its own.

## 3. The AI's answers on the real scan
Capture turned into 24 grouped examples with `lab_pcap_window.py --label PortScan --min-flows 1` (label is `PortScan`, the closest match — the dataset has no separate "service scan" label). Result ([EVALUATION_svc.md](EVALUATION_svc.md)):

| Test | Examples | Valid JSON | Verdict correct | Category correct | Review flag correct |
|---|---|---|---|---|---|
| Real service/OS scan | 24 | 100% | **88%** | **79%** | **88%** |

This is the **weakest real-lab result so far**, and it is reported as such. The 5 wrong answers, read from `errors_svc.jsonl`:

- **3 of 5**: the model answered **normal traffic**, missing the scan entirely. These were likely groups where nmap's OS-detection probes (not a flood of different destination ports) made the traffic look quieter than a typical scan.
- **2 of 5**: the model answered **brute_force** (SSH password guessing) instead of **port_scan**. These groups were dominated by repeated connections to port 22, because nmap's OS fingerprinting sends many separate probes to the one open port it found — which looks, in these flow statistics, like repeated attempts to log in, the same shape as my earlier real SSH brute-force test.

**Why this happened (my read, to check further):** nmap's OS/service detection repeatedly reconnects to a single already-open port to test how it behaves. The training data has one key difference the model has not seen: a scan that settles onto one port after finding it open. The model currently separates "many ports = scan" from "one port, repeated = brute force" quite sharply, and a service scan sits in between.

**Fix to make next:** add real or public examples of this exact shape (repeated connections to ONE already-open port with short, information-gathering exchanges) as its own case, so the model can tell "scan settling on a found port" apart from "SSH brute force."

## Cleanup
Raw capture stays local (gitignored `data/` folder); only findings are published.
