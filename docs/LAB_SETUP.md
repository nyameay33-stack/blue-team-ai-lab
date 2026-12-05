# Lab Setup: my home SOC

Goal: build a small Security Operations Center at home to see how alerts and monitoring work from start to finish.

> Lines starting with **TODO** are details I still need to add from my own notes. Remove them before sharing widely.

## Architecture
A Windows laptop runs VirtualBox. Inside it:

| Machine | Role | Tools |
|---|---|---|
| ubuntu-soc-server | Monitoring server | Ubuntu Server 24.04, Wazuh 4.14 (manager, indexer, dashboard on one VM), Suricata with the Emerging Threats Open ruleset |
| Kali Linux | Test and attack machine, used only against my own lab | Kali 2026.3 |
| TODO machine | Log search and dashboards | Splunk - not yet documented here, lowest priority right now |

**Network layout** (no drawn diagram yet, but the real adapters are documented): each VM has two network adapters -
a NAT adapter for internet access (`ubuntu-soc-server` at `10.0.2.15`, Kali's `eth0` also `10.0.2.15`), and a
VirtualBox **host-only** adapter for lab traffic between the VMs (`ubuntu-soc-server`'s `enp0s8` at `192.168.56.10`,
Kali's `eth1` at `192.168.56.101`). Suricata watches the host-only adapter only, so traffic over the NAT adapter
(for example my own SSH sessions in from Windows) isn't something it sees. A host port-forward (host `2222` to
guest `22`) lets me use SSH/SCP from Windows without being on the host-only network myself.

## 1. VirtualBox and virtual machines
- Created two VMs: `ubuntu-soc-server` and a Kali Linux VM.
- Took snapshots as restore points. Example: `Ubuntu-SOC-Before-Wazuh-Installation`, taken before installing Wazuh, so I can roll back if something breaks.
- Networking: the VM has internet through NAT. I added a port forward (host 2222 to guest 22) so I can use SSH and SCP from Windows.
- The Wazuh dashboard opens from my laptop at `https://192.168.56.10` - that's the VirtualBox host-only adapter (`enp0s8`), confirmed below.

## 2. Wazuh (SIEM and host monitoring)
- Installed on `ubuntu-soc-server`. All components run on the same VM.
- Alerts are stored in `/var/ossec/logs/alerts/alerts.json` and viewed in the dashboard under **Threat Hunting**.
- Agents enrolled: `ubuntu-soc-server` and `kali-soc-agent`.
- TODO: how I installed it (exact commands or guide used) - I didn't keep a record of this at the time.
- What I see: authentication failures and successes, sudo usage, SSH logins, MITRE ATT&CK mapping.

## 3. Splunk
- Installed locally on the Windows laptop (Splunk Enterprise, `localhost:8000`) - separate from Splunk Observability Cloud, a different product I opened by mistake at first.
- No forwarder was ever set up to send Suricata or Wazuh data into it. Installing Splunk locally on Windows already picks up the laptop's own Windows Event Logs by default, so that's what's actually indexed right now - not anything from the lab.
- Checked what's in it on 5 Dec 2026 with `index=* | stats count by index, sourcetype` (screenshot 14): one index (`main`), 3,347,120 events total, all `WinEventLog` (Application, Security, System).
- Looked closer at `WinEventLog:Security` with `index=main sourcetype="WinEventLog:Security" | stats count by EventCode | sort -count` (screenshot 15): 3,268,710 events, but 95% of them (3,106,932) are a single EventCode, 4798 (a user's local group membership was enumerated) - routine Windows background noise, not security-relevant. The rest is mostly 5379 (Credential Manager reads, 124,489) and 4907 (audit setting changes, 23,183), tailing off into normal logon/logoff activity.
- Honest result: no `4625` (failed logon) or any other attack-indicative EventCode anywhere in the list, even after a morning of real nmap scans, an SSH brute-force attempt and a SYN flood test against the lab. That's expected, not a bug - none of those tests touched Windows' own authentication subsystem (the brute-force targeted the Ubuntu VM over SSH; the scans were just port probes). So this data has nothing the AI can usefully train on yet.
- Conclusion: Splunk is running and genuinely indexing data, but not data that overlaps with what Suricata/Wazuh already feed the AI. Making it useful the same way would mean either forwarding Suricata/Wazuh logs into it too (redundant with the existing `feed_watcher.py`/`wazuh_feed_watcher.py` pipeline), or adding real host telemetry such as Sysmon - a separate task, not started. A `splunk_watcher.py` third feed is deferred until there's an actual reason to build one.

## 4. Suricata (network monitoring)
- Installed on `ubuntu-soc-server` on 21 Nov 2026. Wazuh recorded the installation as a burst of 201 package alerts in 10 minutes.
- Watches the host-only network interface `enp0s8` (`192.168.56.10`) - the same network Kali's `eth1` sits on. It doesn't see traffic on the NAT adapter (`enp0s3`), so my own SSH sessions in from Windows over the port-forward aren't in its logs.
- Rule set: the Emerging Threats Open ruleset, plus a custom local rule (`local.rules`, see screenshot 6 below) for detecting SYN scans.
- Alerts are written to `/var/log/suricata/eve.json`.

## 5. Kali Linux
- Used only against my own lab, never anyone else's systems:
  - `nmap -sS` SYN port scans
  - `nmap -sV -A` service/OS detection scans
  - `hydra` SSH brute-force attempts against a throwaway account I created and removed afterward

## 6. Tests and what the tools showed
| What I did | Which alert appeared |
|---|---|
| Ran `sudo` on the Ubuntu server | Rule 5402, Successful sudo to ROOT (MITRE T1548.003) |
| Typed a wrong password | Rules 5503 and 2501, failed login |
| Logged in over SSH | Rule 5715, sshd authentication success |
| Kali `nmap -sS` SYN scan | Suricata custom rule, "LAB Possible SYN port scan" (screenshots 6, 12) |
| Kali DHCP request (before any attack rule existed) | Suricata, "ET INFO Possible Kali Linux hostname in DHCP Request Packet" (screenshot 11) |
| Kali `nmap -sV -A` service/OS scan | Suricata, "ET SCAN Potential SSH Scan OUTBOUND" and "SURICATA HTTP invalid content length field in request" (screenshot 13) |
| First `nmap -sS` scan, before the detection rule existed | No alert raised at all - an honest negative result (screenshot 10) |
| Checked what Splunk has indexed | Windows Event Logs only (3.27M events, 95% routine EventCode 4798) - no lab attack signal present (see section 3) |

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

### 5 December 2026 - checking what Splunk actually has (see section 3)

14. **[Splunk: one index, three Windows Event Log sourcetypes](images/2026-12-05_splunk-index-sourcetype-overview.jpg)** -
    `index=* | stats count by index, sourcetype`, 3,347,120 events total, all
    `WinEventLog` - confirms nothing from Suricata or Wazuh has ever been forwarded
    into Splunk.
15. **[Splunk Security log: 95% is one routine EventCode](images/2026-12-05_splunk-security-eventcode-breakdown.jpg)** -
    `index=main sourcetype="WinEventLog:Security" | stats count by EventCode | sort
    -count`, run right after a morning of real nmap scans, an SSH brute-force attempt
    and a SYN flood test against the lab. No `4625` (failed logon) anywhere, and
    3,106,932 of 3,268,710 events are EventCode 4798 (group membership enumeration) -
    an honest result showing this data has nothing to train the AI on yet, not a
    hidden success dressed up as one.
