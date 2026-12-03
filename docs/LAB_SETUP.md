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
