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
TODO: add screenshots to `docs/images/`. Hide passwords and any public IP addresses first.
