# Lab test: a real SYN port scan, seen by Wireshark and Suricata

29 Nov 2026. Only facts I checked myself on my own lab are listed here. Anything not yet done is marked as such.

## What I did
My own Kali VM (`192.168.56.101`) scanned my own Ubuntu server (`192.168.56.10`) on the host-only network:
`ping` (3 packets) and then `nmap -sS 192.168.56.10`. No other machine was touched.

## 1. Capturing it
- Wireshark on the Windows host (adapter "Ethernet 3") showed **nothing** of the VM-to-VM traffic. The host only sees traffic that passes through it.
- Capturing inside the Ubuntu server worked: `sudo tcpdump -i enp0s8 -w ~/lab_capture.pcap`, copied to the laptop with `scp -P 2222`, then opened in Wireshark. The capture is 157,739 bytes.
- The raw capture stays local (it is in the gitignored `data/` folder). Only the findings are published.

## 2. What Wireshark showed
- One source (`192.168.56.101`, always source port 45000) sent SYN packets to many different ports within a few milliseconds (ports 5900, 3389, 135, 22, 110, 80, 1723, 256, 139, 1720, 554 and more are visible in the first rows).
- Closed ports answered `RST, ACK`.
- Port 22 (SSH) answered `SYN, ACK`, and Kali then sent `RST` instead of completing the connection. This is a half-open ("SYN") scan: it finds the open port without opening a full connection.
- Counted with `lab_pcap_window.py`: **1,000 connections from Kali, to 1,000 different destination ports, 100% carrying no data** (Wazuh's own port 1514 traffic left out).

## 3. What Suricata said (`/var/log/suricata/eve.json`)
Alerts with source `192.168.56.101` (counts over the whole log, not only this scan; the top of the list was cut off in my screenshot, so only the lines I could read are shown):

| Alerts | Signature |
|---|---|
| 5 | ET SCAN NMAP OS Detection Probe |
| 3 each | ET SCAN Suspicious inbound to PostgreSQL 5432, Oracle SQL 1521, mySQL 3306, MSSQL 1433; ET SCAN Potential VNC Scan 5800-5820 |
| 1 each | SURICATA HTTP invalid content length field in request; ET SCAN Potential SSH Scan; ET INFO TLS Handshake Failure |

My own rule also fired. It is in `/var/lib/suricata/rules/local.rules`:

```
alert tcp any any -> $HOME_NET any (msg:"LAB Possible SYN port scan"; flags:S; threshold:type both, track by_src, count 20, seconds 5; classtype:attempted-recon; sid:1000001; rev:1;)
```

- Suricata loaded 53,554 rules with 0 failed (log entry 13:45:12).
- Sid 1000001 appears **6 times** in `eve.json`, all from `192.168.56.101`, at (UTC): 05:21:57, 05:34:26, 05:34:45, 05:34:57, 14:02:48 and **14:06:02**.
- The 14:06:02 alert has source port 45000, the same as the capture above, so it is this scan.

## 4. Turning the real scan into a test for the AI
`lab_pcap_window.py` reads the capture, builds the connections started by the attacker, splits them into groups of 50 (the same shape as the public-data examples, addresses hidden) and writes the examples. Result: **20 groups from 1,000 connections**, all with the reference answer "port scan". Each group: 50 destination ports, 100% no data, about 1 SYN, 1 ACK and 1 RST per connection.

## 5. The AI's answers on the real scan
The one model (base + adapter from the grouped training run) had never seen this capture. Result on the 20 groups ([EVALUATION_lab.md](EVALUATION_lab.md)):

| Test | Examples | Valid JSON | Verdict correct | Category correct | Review flag correct |
|---|---|---|---|---|---|
| Real lab SYN scan | 20 | 100% | 100% | 100% | 100% |

0 wrong answers. **How much this proves (limits):**
- The 20 groups all come from **one scan**, so they are near-copies of each other. This is closer to one test than twenty.
- It contains **attacks only**. It says nothing about false alarms on normal traffic, which is the model's known weak spot (88% on the public grouped test).
- A SYN scan is the most textbook pattern (many ports, no data), and the model trained on many public examples of it. A harder or quieter scan may behave differently.
- It confirms the model transfers from the public dataset to a real capture of my own lab for this one attack type. Other attack types in my lab are untested.

## Not done yet (so no result is claimed)
- Whether Wazuh alerted on this scan.
- Service scan (`nmap -sV`) and SSH password-guessing tests.

## Mistake I corrected during this session
I first read my own alert count list wrongly and thought my rule had not fired, because the highest counts scrolled off the top of the screenshot. Reading the rule's own log lines showed it had fired at 14:06:02.
