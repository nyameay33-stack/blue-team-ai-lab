# Lab Setup: my home SOC

Goal: build a small Security Operations Center at home to see how alerts and monitoring work from start to finish.

> Lines starting with **TODO** are details I still need to add from my own notes. Remove them before sharing widely.

## Architecture
A Windows laptop runs VirtualBox. Inside it:

| Machine | Role | Tools |
|---|---|---|
| ubuntu-soc-server | Monitoring server | Ubuntu Server 24.04, Wazuh 4.14 (manager, indexer, dashboard on one VM) |
| Kali Linux | Test and attack machine, used only against my own lab | Kali 2026.3 |
| TODO machine | Log search and dashboards | Splunk |
| TODO machine | Network monitoring of my own network | Suricata |

TODO: add a network diagram (draw.io) showing how the machines connect.

## 1. VirtualBox and virtual machines
- Created two VMs: `ubuntu-soc-server` and a Kali Linux VM.
- Took snapshots as restore points. Example: `Ubuntu-SOC-Before-Wazuh-Installation`, taken before installing Wazuh, so I can roll back if something breaks.
- Networking: the VM has internet through NAT. I added a port forward (host 2222 to guest 22) so I can use SSH and SCP from Windows.
- The Wazuh dashboard opens from my laptop at `https://192.168.56.10` (looks like a VirtualBox host-only network). TODO: confirm the adapter setup.

## 2. Wazuh (SIEM and host monitoring)
- Installed on `ubuntu-soc-server`. All components run on the same VM.
- Alerts are stored in `/var/ossec/logs/alerts/alerts.json` and viewed in the dashboard under **Threat Hunting**.
- TODO: how I installed it (commands or guide used) and what I enrolled as agents.
- What I see: authentication failures and successes, sudo usage, SSH logins, MITRE ATT&CK mapping.

## 3. Splunk
- TODO: where it is installed, how data gets into it, and what I search for.

## 4. Suricata (network monitoring)
- Monitors my own network.
- Installed on `ubuntu-soc-server` on 21 Nov 2026. Wazuh recorded the installation as a burst of 201 package alerts in 10 minutes.
- TODO: where it is installed, which network interface it watches, rule set used, and where its alerts go (`eve.json`).

## 5. Kali Linux
- TODO: what I use it for (for example scans or login tests against my own lab only).

## 6. Tests and what the tools showed
| What I did | Which alert appeared |
|---|---|
| Ran `sudo` on the Ubuntu server | Rule 5402, Successful sudo to ROOT (MITRE T1548.003) |
| Typed a wrong password | Rules 5503 and 2501, failed login |
| Logged in over SSH | Rule 5715, sshd authentication success |
| TODO: add Suricata and Splunk tests | |

## 7. Problems and fixes
See the troubleshooting table in [PROGRESS.md](PROGRESS.md).

## Screenshots
All IP addresses are blacked out before anything here is published, per the rule above.

These five are from 3 December 2026, the day the Wazuh side of the signed live-feed
pipeline (see the "Built the signed live-feed pipeline" entries in
[PROGRESS.md](PROGRESS.md)) was deployed and actually verified end to end for the
first time, including a real bug found and fixed along the way - not a clean,
edited-after-the-fact run.

1. **[One-off SSH timeout](images/2026-12-03_wazuh-watcher-ssh-timeout.jpg)** -
   `wazuh_feed_watcher.py`'s very first attempt to reach the Wazuh VM over SSH timed
   out after 10 seconds. Turned out to be transient, not a real fault - see the next
   screenshot.
2. **[Manual SSH check, then restart](images/2026-12-03_manual-ssh-check-and-restart.jpg)** -
   running the exact same SSH command by hand, right after the timeout, returned the
   file size instantly (`1556871`) with no password prompt - confirming the VM, the
   dedicated SSH key, and the `alerts.json` permission fix were all genuinely fine.
   The watcher was then restarted.
3. **[The real bug, in Adwoa's own log](images/2026-12-03_signing-key-bug-401s.jpg)** -
   every single `POST /feed` request was rejected with `401 Unauthorized`, consistently,
   not intermittently. Traced to a real bug in `server.py`: the signing key was
   hex-decoded correctly only on Adwoa's very first-ever boot; every restart after
   that silently loaded the wrong key. Fixed in `server.py` (commit `f4dedba`).
4. **[Wazuh pipeline verified, after the fix](images/2026-12-03_wazuh-pipeline-verified.jpg)** -
   `wazuh_feed_watcher.py` pulled 130 real alerts from the VM over SSH, signed them,
   and Adwoa accepted them and returned a verdict (`['normal']`) - the first real,
   end-to-end success for the Wazuh side of the pipeline.
5. **[Suricata's side, quiet and correct, right alongside it](images/2026-12-03_suricata-side-quiet-after-fix.jpg)** -
   confirms the same signing-key fix was deployed, and shows `feed_watcher.py`
   (the Suricata watcher) correctly reporting "no new alerts this window" at the same
   time Wazuh's watcher was succeeding above - both pipelines running together,
   without interfering with each other.

### 29 November 2026 - the real attack sessions that produced training/evaluation data

These four are from the real attacks run against my own lab that day (see the
matching journal entries above for full detail and honest limits on each result -
these screenshots are evidence for those write-ups, not a replacement for them).

6. **[The custom SYN-scan detection rule, loaded with 0 failures](images/2026-11-29_syn-scan-detection-rule.jpg)** -
   `local.rules` on the Suricata VM: `alert tcp any any -> $HOME_NET any (msg:"LAB
   Possible SYN port scan"; flags:S; threshold:type both, track by_src, count 20,
   seconds 5; classtype:attempted-recon; sid:1000001; rev:1;)`, confirmed loaded by
   Suricata's own log with "0 rules failed." This is the rule that fired at 14:06:02
   UTC when Kali's `nmap -sS` scan hit the lab - see "Real SYN scan captured" below.
7. **[The AI's result on the real SYN scan: 20 of 20](images/2026-11-29_syn-scan-ai-result-20of20.jpg)** -
   the fine-tuned model, never shown this capture before, scored 100% on valid JSON,
   verdict, category, and human-review flag across all 20 real groups made from that
   scan. Honestly, this is one scan and an easy attack pattern - see "The AI
   recognised the real lab scan" above for the stated limits.
8. **[The AI's result on a real SSH brute-force attempt](images/2026-11-29_ssh-bruteforce-ai-result.jpg)** -
   a password-guessing attack run with `hydra` from Kali against a throwaway account
   on my own server, then the account removed. The model, never shown this capture,
   got the verdict, category, severity, and recommended steps right. One real
   example, not a statistic - see "Real SSH brute force caught by all three tools"
   above.
9. **[The AI's weakest real result: a full service/OS scan](images/2026-11-29_service-scan-ai-result.jpg)** -
   `nmap -sV -A` against my own server scored only 88% verdict / 79% category / 88%
   review-flag on 24 real groups - the lowest real-lab score so far, and published
   as such. The cause (nmap's OS-detection probes look like SSH brute force in the
   flow statistics, and Suricata made the same mistake independently) is explained in
   "Real service/OS scan" above.
10. **[The first scan - no alert raised, an honest negative result](images/2026-11-29_first-scan-no-alert.jpg)** -
    `nmap -sS -p 1-1000` run from Kali against my own lab host, before Suricata's
    `EXTERNAL_NET` fix and the custom rule even existed. Port 22 (ssh) and 443
    (https) open, 998 closed - and it raised **no alert at all**. This is the
    honest starting point in "Updates, first Kali scan and getting Suricata to
    alert" above, published as-is rather than skipped because it looks like
    nothing happened.
11. **[The first alert the lab ever produced - informational, not an attack](images/2026-11-29_first-dhcp-informational-alert.jpg)** -
    `"ET INFO Possible Kali Linux hostname in DHCP Request Packet"`, pulled straight
    from Suricata's `eve.json` over SSH. It fired before any attack rule was written -
    just Kali's own DHCP request being noticed. Context for the custom rule that
    came next.
12. **[The historic first-detected attack: 05:21:57 UTC](images/2026-11-29_first-detected-attack-synscan.jpg)** -
    the custom `"LAB Possible SYN port scan"` rule firing for the real first time,
    timestamp `2026-11-29T05:21:57` - the exact moment this lab went from "silently
    scanned" to "a rule actually caught it," described in "Updates, first Kali scan
    and getting Suricata to alert" above.
13. **[Service/OS scan: the two alerts it actually triggered](images/2026-11-29_service-scan-subalerts.jpg)** -
    `nmap -sV -A` producing `"ET SCAN Potential SSH Scan OUTBOUND"` (05:34:58 UTC)
    and `"SURICATA HTTP invalid content length field in request"` (05:35:04 UTC) -
    the same scan whose AI evaluation result (88% verdict / 79% category) is
    screenshot 9 above.
