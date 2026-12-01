# Incident Reports

These are written the way a SOC analyst would write them after a real incident: what happened, when, how it was detected, what the impact was, and what was done about it — not just "here's a scan, here's a score." Every incident below was an **authorized test against my own lab VM or my own home-network devices**, run by me (Oteng), so there is no real compromise and no real victim. They are written up anyway because that is the habit a real SOC analyst needs, and because a clean incident report is good portfolio material.

Only facts I checked myself (packet captures I still have, files I can read, or evaluation reports already published) are in here. Anywhere I can't verify something, it's marked "not verified" or "pending" rather than guessed at.

---

## IR-2026-11-30-01 — Reconnaissance: OS/Service Detection Scan

| Field | Value |
|---|---|
| **Date/time (Dubai, UTC+4)** | 30 Nov 2026, 20:27:18 – 20:27:47 (29.2 s) |
| **Classification** | Reconnaissance — MITRE ATT&CK T1595 (Active Scanning) |
| **Source** | Kali VM, `192.168.56.101` (my own attack VM) |
| **Target** | Ubuntu lab server, `192.168.56.10` (my own VM) |
| **Network** | VirtualBox host-only (isolated lab segment) |
| **Severity (for training purposes)** | N/A — authorized test, no real impact |
| **Status** | Closed |

**Summary.** An OS/service fingerprinting scan (nmap-style `-A`/`-sV` probing) was run from the Kali VM against the Ubuntu lab server as part of a live attack-chain demonstration. 2,281 packets were captured over 29 seconds.

**Evidence.** Raw capture `os_detection.pcap` (2,281 packets), kept local (gitignored). Converted into 22 windowed training examples by `lab_pcap_window.py`.

**Detection & analysis.**
- Suricata/Wazuh: **not available for this capture** — the logs for this specific test session were never successfully pulled off the Ubuntu VM (an scp transfer was started and interrupted; see "Open items" below). A separate, earlier OS-detection test on 29 Nov *was* cross-checked against Suricata and is documented in [LAB_SERVICE_SCAN.md](LAB_SERVICE_SCAN.md) — that result is **not** this capture and shouldn't be read as covering it.
- AI model: these 22 examples were merged into the `home_scan` dataset (alongside the home-network scans below) and evaluated as part of [EVALUATION_home_scan_v1.md](EVALUATION_home_scan_v1.md) — **100% verdict, category and review-flag correct** on the held-out test split (19 examples total in that split, mixed scan types).

**Impact.** None — own lab, authorized.

**Actions taken.** None required. Data retained for model training/testing only.

**Follow-up.** Retry the Suricata/Wazuh pull for this session so a real IDS/HIDS cross-check exists for this exact capture, the way the 29 Nov tests have.

---

## IR-2026-11-30-02 — Credential Access: SSH Brute-Force Attempt

| Field | Value |
|---|---|
| **Date/time (Dubai, UTC+4)** | 30 Nov 2026, 20:30:47 – 20:31:09 (22.0 s) |
| **Classification** | Credential Access — MITRE ATT&CK T1110 (Brute Force) |
| **Source** | Kali VM, `192.168.56.101` |
| **Target** | Ubuntu lab server, `192.168.56.10`, port 22/tcp |
| **Network** | VirtualBox host-only |
| **Status** | Closed |

**Summary.** A short SSH password-guessing run against the lab server. 176 packets captured over 22 seconds — much smaller than the earlier, dedicated brute-force test documented in [LAB_SSH_BRUTEFORCE.md](LAB_SSH_BRUTEFORCE.md) (which used a disposable test account and ran a full 8-password list); this one was a brief pass during the live demo chain.

**Evidence.** Raw capture `ssh_bruteforce.pcap` (176 packets), kept local. Converted to **1** windowed example by `lab_pcap_window.py --label SSH-Patator`.

**Detection & analysis.**
- Suricata/Wazuh: not available for this capture (same gap as IR-01 — logs never retrieved for this session).
- AI model: the 1 example ended up in `home_bf_realtest.jsonl` and is the sole example in [EVALUATION_home_bf_v1.md](EVALUATION_home_bf_v1.md) — **100% correct** (verdict, category, review flag all right). **Caveat worth flagging:** with only 1 example this is a demonstration, not a measured accuracy, and I can't independently confirm this exact window matches a genuine multi-attempt brute-force shape rather than one or two login attempts — worth a manual look at the underlying example before trusting it too far.

**Impact.** None.

**Actions taken.** None required.

**Follow-up.** Re-run a proper multi-password brute-force test in this same live-chain session style if a cleaner SSH brute-force example set is wanted for training.

---

## IR-2026-11-30-03 — Impact: Denial-of-Service (4 vectors)

| Field | Value |
|---|---|
| **Date/time (Dubai, UTC+4)** | 30 Nov 2026, 20:33:54 – 20:37:27 |
| **Classification** | Impact — MITRE ATT&CK T1499 (Endpoint DoS) / T1498 (Network DoS) |
| **Source** | Kali VM, `192.168.56.101` |
| **Target** | Ubuntu lab server, `192.168.56.10` |
| **Network** | VirtualBox host-only |
| **Status** | Closed |

**Summary.** Four flood-style DoS tests were run back-to-back against the lab server:

| Sub-test | Window (Dubai, UTC+4) | Duration | Packets |
|---|---|---|---|
| SYN flood → port 80 | 20:33:54–20:34:22 | 27.2 s | 150,780 |
| SYN flood → port 22 | 20:34:40–20:35:21 | 41.1 s | 473,530 |
| UDP flood → port 53 | 20:35:24–20:35:46 | 22.1 s | 52,636 |
| Slow/low-rate flood → port 443 | 20:36:58–20:37:27 | 28.8 s | 430 |

A fifth variant (an ICMP flood, per the session's plan) does not have a corresponding capture file — ICMP-only traffic isn't convertible by `lab_pcap_window.py` (it only builds flows from TCP/UDP packets), so if it was run, no usable training data came out of it. Not claiming it happened or didn't — just that there's no surviving evidence either way.

**Evidence.** Four raw captures (`dos_syn80.pcap`, `dos_syn22.pcap`, `dos_udp53.pcap`, `dos_slow443.pcap`), all kept local. Converted into 1,311 / 1,311 / 1,052 / 3 windowed examples respectively (3,677 total) — far more raw material than any other test in this session, because a flood produces thousands of near-identical connections in seconds.

**Detection & analysis.**
- Suricata/Wazuh: not available for this capture (same gap).
- AI model: **this is the weakest-documented part of the session.** Only a small, uneven slice of these 3,677 generated examples actually made it into the `home_dos` training/test files — spot-checking the underlying text against `home_dos_train.jsonl`/`home_dos_realtest.jsonl` shows most of the SYN-flood examples (well over a thousand each) were **not** carried through, while the UDP-flood (port 53) examples were. `home_dos` ends up with 63 examples total (44 train / 19 test), evaluated in [EVALUATION_home_dos_v1.md](EVALUATION_home_dos_v1.md) at **100% verdict correct, 95% category correct** — but that 63-example set is not a representative sample of all four DoS sub-types in equal measure, and the SYN-flood variants (the two largest, most "textbook DoS" captures) appear under-represented.

**Impact.** None — own VM, authorized, no other systems touched. VirtualBox host-only network means it never left the laptop.

**Actions taken.** None required. Lab server was fully responsive again after each test ended (no lasting effect observed, not formally timed).

**Follow-up (real gap, worth fixing):**
1. Decide deliberately how many examples to keep from each DoS sub-type (instead of whatever subsampling happened implicitly) so the dataset doesn't quietly under-represent SYN floods.
2. Add a dedicated `dos_vN` evaluation tag (the way `lab_scan`, `svc_scan`, `bf` each have their own) instead of folding DoS results only into the mixed `home_dos` set, so DoS performance can be tracked on its own.

---

## IR-2026-11-30-04 — Reconnaissance: Port Scans (default + aggressive timing)

| Field | Value |
|---|---|
| **Date/time (Dubai, UTC+4)** | 30 Nov 2026, 20:38:41 – 20:39:08 |
| **Classification** | Reconnaissance — MITRE ATT&CK T1595 |
| **Source** | Kali VM, `192.168.56.101` |
| **Target** | Ubuntu lab server, `192.168.56.10` |
| **Status** | Closed |

**Summary.** Two port scans, back to back: default nmap timing (6.4 s, 2,062 packets) and `-T4` aggressive timing (7.9 s, 2,022 packets). A third variant at `-T1` ("paranoid" timing, up to 15 s between probes) was started but cancelled partway through because it was taking too long to be practical for a live demo — no usable capture from that attempt.

**Evidence.** `portscan_default.pcap`, `portscan_t4.pcap`, kept local. 21 and 20 windowed examples respectively.

**Detection & analysis.**
- Suricata/Wazuh: not available for this capture.
- AI model: merged into `home_scan`, same evaluation as IR-01 — **100%** on the held-out split. The default and -T4 scans are both the classic "many ports, no data" shape the model already handles well; -T1 (which would have looked much quieter, fewer probes per second) was never actually tested.

**Impact.** None.

**Follow-up.** If a quiet/slow scan example is wanted (the shape most likely to be missed as "normal traffic"), the -T1 test should be re-run with a longer time budget set aside for it.

---

## IR-2026-11-30-05 — Reconnaissance & Testing: Home Network Devices

| Field | Value |
|---|---|
| **Date** | Night of 30 Nov → 1 Dec 2026 (Dubai time); exact clock times not preserved — see note below |
| **Classification** | Reconnaissance (T1595) + authorized exploitation testing |
| **Source** | Kali VM, bridged adapter onto the real home Wi-Fi (`192.168.8.0/24`) |
| **Targets** | Real home devices, scope confirmed explicitly before starting (home network only) |
| **Status** | Closed |

**Summary.** With my brothers watching, I scanned and tested real devices on my own home network:

| IP | Identified as | What was done |
|---|---|---|
| `192.168.8.13` | My phone | Scanned (self-identified by me from the device) |
| `192.168.8.2` | Unidentified at the time | Scanned |
| `192.168.8.11` | My laptop (confirmed by checking the laptop's own IP) | Scanned |
| `192.168.8.45` | An AirPlay/AirTunes service (identified by nmap service detection) | Scanned; further action on this one was explicitly declined ("I won't do the brute force on this one") |
| A device with a port above 44000 open | Unknown service, but confirmed open | Scanned/probed by agreement, since it was within the authorized home-device scope |

**Note on precision.** This timeline was reconstructed after the fact from a single long capture, by binning packets into 1-second windows and looking at traffic-pattern shifts (packet rate, destination-port spread) rather than from a live, timestamped log — the session ran live and nothing was logged with timestamps as it happened. So the *order* of events above is solid; exact clock times for each individual device test are not.

**Evidence.** The raw packet captures from this part of the session were processed into training examples (`home_scan`, `home_dos`, `home_bf`, `home_normal`) but the raw pcaps themselves were not retained in this cloud workspace — only on the laptop, and only as derived JSONL by the time of this report. This is noted as a gap, not hidden.

**Detection & analysis.**
- Suricata/Wazuh: **does not apply** — these are real home consumer devices, not monitored by the lab's Wazuh/Suricata setup (that only watches the Ubuntu lab VM). No IDS/HIDS coverage exists for the home network itself.
- AI model: evaluated as part of `home_scan_v1` (100%) and `home_dos_v1` (100% verdict / 95% category) above — the home-device traffic and the lab-VM traffic from IR-01/03/04 were evaluated together, not separately, so a home-only score isn't currently available on its own.

**Impact.** None — all devices are mine or my brothers' and the test was agreed beforehand. No data was exfiltrated or damaged; this was reconnaissance plus connection-pattern testing only.

**Actions taken.** None required.

**Follow-up.** If home-network-specific accuracy is wanted as its own number (separate from the lab VM), the two sources would need to be split into separate evaluation tags rather than combined into one `home_*` file.

---

## Baseline-2026-11-30 — Home Network Normal-Traffic Capture (not an incident)

| Field | Value |
|---|---|
| **Date** | Night of 30 Nov → 1 Dec 2026 (Dubai time) |
| **Purpose** | Baseline / false-positive reduction, not an attack |
| **Duration** | ~1 hour of passive capture on the home network |
| **Status** | Closed |

**Summary.** About an hour of ordinary home-network traffic was captured passively (no attack running) specifically to give the model more real "this is normal, don't alarm" examples — one of the two known weaknesses going into this session (the other being OS-scan-vs-brute-force confusion, addressed above).

**Evidence.** Converted into `home_normal.jsonl` — 150 examples total (105 train / 45 test).

**Detection & analysis.** AI model evaluated in [EVALUATION_home_normal_v1.md](EVALUATION_home_normal_v1.md): **100% correct** on all 45 held-out examples (verdict, category and review-flag). This is the best possible outcome for the stated goal of this capture, though 45 examples from one hour on one home network is still a small, single-environment sample — a different home network's "normal" could look different.

**Follow-up.** Capture normal traffic on a different network/time of day if possible, to avoid the model learning "normal" as narrowly as "this one home network, this one evening."

---

## Open items carried over from this session

1. **Suricata/Wazuh logs for the 30 Nov live-demo session were never retrieved.** An `scp` relay (Ubuntu → Kali → Windows) was started, the password was entered, but the transfer was interrupted (`^C`) before any file completed. This means every incident above (IR-01 through IR-04) has no IDS/HIDS cross-check, unlike the separately-dated 29 Nov tests in `LAB_SYN_SCAN.md`, `LAB_SSH_BRUTEFORCE.md` and `LAB_SERVICE_SCAN.md`, which do. Retrying this transfer is the single most useful next step for these reports.
2. **DoS dataset imbalance (IR-03).** Most of the 3,677 generated DoS examples didn't make it into the training/test files that were actually used, and what did carry through isn't evenly spread across the four sub-types.
3. **`home_bf` is a single example**, and it's worth a manual check that it genuinely reflects brute-force-shaped traffic rather than an artifact of how the capture was windowed.
4. All of the AI-model numbers in this document are from the **v1/v3 round of evaluation** (the one later found to have had `public_train.jsonl` silently dropped from training — see `docs/FINETUNE.md`, "THE FULL RETRAIN COMMAND"). That bug affected the public single-flow test set specifically, not these grouped real-capture test sets, so the v1/v3 numbers above should still hold — but once the `v4`/`v2` evaluation sweep from the corrected retrain finishes, these reports should be updated with the new tags for completeness.
