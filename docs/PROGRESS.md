# Lab Journal

How the lab itself was built is in [LAB_SETUP.md](LAB_SETUP.md). This journal covers the AI project that sits on top of it.

## 2026-12-03 (Dubai time): Wazuh side verified end to end - and a real signing-key bug found and fixed along the way

Followup to the two entries below. Did the actual run tonight, not Sunday - both
blockers were clear so there was no reason to wait.

**Verified, for real, on the laptop:** started Adwoa and both watchers
(`feed_watcher.py` for Suricata, `wazuh_feed_watcher.py` for Wazuh) together.
`wazuh_feed_watcher.py` pulled real alerts from `ubuntu-soc-server` over SSH with the
dedicated key, no password prompt, batched them, signed them, and posted to `/feed`.
Adwoa accepted a batch of 130 real Wazuh alerts and returned a verdict
(`['normal']`), logged like every other feed result. Suricata's side stayed correctly
quiet in parallel ("no new alerts this window"). Both pipelines are now proven live,
side by side, not just unit-tested.

**Honestly, it took longer than it should have, and the real cause was a genuine bug
in my own code, not a laptop/VM problem:**
- First attempt: `401 Unauthorized` on every single `/feed` POST, consistently, not a
  one-off. Traced it to `load_or_create_signing_key()` in `server.py`: the branch for
  "key file already exists" (every restart after the very first one ever) returned
  the raw file bytes without hex-decoding them, while the "generate a new key" branch
  (and both watcher scripts, correctly, every time) decoded the hex text back to the
  real 32-byte key. So Adwoa's in-memory signing key was silently wrong on every
  restart after the first - meaning the live-feed pipeline could only ever have
  worked by accident, the one time Adwoa happened to be on its first-ever boot. Fixed
  by making both branches decode the same way. This was a real correctness bug, not a
  one-off glitch, and it would have kept failing silently forever without being
  caught here.
- Also hit, along the way, and worth being honest about: a stale/browser-cached ZIP
  download from GitHub that didn't actually contain the latest commit despite the
  page showing it; Windows auto-renaming a freshly extracted folder to add " - Copy"
  because an old one with the same name still existed; one single SSH timeout to the
  VM that turned out to be a one-off (a direct retry worked instantly); and Adwoa's
  server simply not being open at one point, which looked like a pipeline bug but
  wasn't one.

**Next:** the planned Sunday (2026-12-06) session - generate real attack traffic from
the Kali VM / brother's laptop against the lab (own devices only, per the lab's safe
scope) with both pipelines running, and use the live, signed verdicts as genuine
training/evaluation material.

## 2026-12-03 (Dubai time): Wazuh side's two blockers cleared - ready to test Sunday

Followup to the entry below. Did the one-time setup live, same evening:
1. Generated a dedicated key-only SSH credential (`~/.ssh/wazuh_pull`, no passphrase)
   on the laptop and authorized it on `ubuntu-soc-server` - confirmed working (no
   password prompt at all for a plain SSH command).
2. `sudo usermod -aG wazuh kwaku-oteng` on the VM (typed interactively, with `ssh -t`
   so sudo could actually show its password prompt - a plain non-interactive `ssh
   user@host "sudo ..."` fails with "a terminal is required to read the password"),
   then rebooted the VM for the new group membership to take effect.

**Verified after reboot:** `ssh -i wazuh_pull kwaku-oteng@192.168.56.10 "head -c 1
/var/ossec/logs/alerts/alerts.json"` printed `{` instead of "Permission denied" - the
file is now readable with no sudo needed. Filled in `VM_USER = "kwaku-oteng"` in
`wazuh_feed_watcher.py` (previously a placeholder).

**Still true, honestly:** the script itself has not been run yet - only the
connectivity and permissions it depends on have been confirmed. Actually running
`wazuh_feed_watcher.py` against live Wazuh alerts, the same way the Suricata side was
confirmed today, is still the Sunday task, alongside generating real attack traffic.

## 2026-12-03 (Dubai time): Wazuh side of the live feed built, not yet verified

Wrote `adwoa_app/wazuh_feed_watcher.py`, the Wazuh counterpart to `feed_watcher.py`.
Same signing scheme, same `/feed` endpoint, different source: this one pulls new
alerts from `ubuntu-soc-server` (192.168.56.10) over SSH instead of reading a local
file, since Wazuh's manager and its `alerts.json` live on that VM, not the Windows
laptop where Adwoa runs.

**Honestly, this is built but not tested yet - two real blockers, both on my end to
respect, not code bugs:**
1. I don't type passwords on the laptop owner's behalf, and this VM is currently
   SSH-password-only. The script is written to use a dedicated SSH key instead
   (`~/.ssh/wazuh_pull`, generated and authorized by hand, once - instructions are in
   the script's own docstring), so the watcher can run unattended afterward without
   ever prompting for a password every 2 minutes. That one-time key setup hasn't been
   done yet.
2. `alerts.json` was noted back on 28 Nov as `Permission denied` for a plain login
   (it belongs to the `wazuh` user) - never confirmed fixed. The script deliberately
   does not attempt `sudo` itself (same reasoning: unattended + password don't mix),
   so this needs the VM side sorted first too (most likely: add the SSH user to the
   `wazuh` group).

**Next:** do the one-time key setup and the permission check, then actually run
`wazuh_feed_watcher.py` against real Wazuh alerts and confirm it end to end the same
way the Suricata side already was today - planned for Sunday alongside the live
attack-traffic session.

## 2026-12-03 (Dubai time): Signed live-feed pipeline verified running, end to end, on the real laptop

**Verified today, on the actual laptop (not just the sandbox-run unit test from earlier):**
ran Suricata, Adwoa's updated `server.py`, and `feed_watcher.py` together for real. Confirmed:
- `server.py` generated `feed_signing.key` on first launch, as designed.
- `feed_watcher.py` tailed the real `eve.json`, found 5 real alerts (genuine DNS lookups to
  `lovable.dev` and `githubusercontent.com` made by this machine), signed them, and posted
  to `/feed`.
- Adwoa accepted the signed batch (`POST /feed 200 OK` in the server log), ran it through
  the model, and returned a sensible verdict (`normal`/`info_change`, flagged the source IP
  to check) - logged to `live_feed_results.jsonl`.
- After that, with Suricata genuinely running (confirmed via `Get-Process suricata`) but the
  network quiet, `feed_watcher.py` correctly printed "no new alerts this window" every 2
  minutes instead of sending empty or fabricated batches - the right behavior, not a bug.

**Honestly unresolved from today:** Suricata was found not running at one point (process
list came back empty) even though `eve.json` had just-captured real alerts in it - almost
certainly because it had been started earlier in the session and had already stopped by the
time it was checked, not because Adwoa or the watcher did anything wrong. Worth setting
Suricata up to run persistently (a scheduled task or service) rather than relying on someone
remembering to start it by hand in a window, before relying on this for a real training
session.

**Next (planned for Sunday, 2026-12-06):** generate real attack traffic against the lab
(from the Kali VM / brother's laptop, consistent with the lab's safe scope - own devices
only) with the full pipeline running, and use the live, signed verdicts Adwoa produces as
genuine training/evaluation material - not synthetic examples.

## 2026-12-03 (Dubai time): Built the signed live-feed pipeline (Suricata -> Adwoa), dropped n8n

**Goal:** get Suricata's live alerts flowing into Adwoa automatically, with a hard
requirement I set myself: Adwoa must only ever act on a log batch that carries my
own key signature, so nobody (and nothing) can hand her fake "instructions" dressed
up as log content and have her treat them as real.

**What changed first:** I'd planned to use n8n as the middleman (a key-signed workflow
between the logs and Adwoa) but had actually abandoned that setup last month in favor
of working directly with Claude. Checking the laptop confirmed it: no n8n process on
its default port 5678, no n8n install under Program Files, and the "Connect n8n"
screen I'd found was Claude's own n8n connector, not anything pointing at a running
instance of mine. Separately, `nod.n8n.io` turned out to be a different product
("Nod," a research-preview personal agent) by the same company - easy to confuse with
n8n itself, not related to this pipeline. Decision: skip the n8n middleman entirely
and build the signing directly into Adwoa's own server, since that's one less moving
part (and no account/credits needed either).

**What I built, in `adwoa_app/`:**
- `server.py`: generates a random 32-byte signing key on first run
  (`feed_signing.key`, gitignored - per-machine secret, never pushed) and adds a
  `/feed` endpoint. That endpoint checks the `X-Signature` header (HMAC-SHA256 over
  the raw request body) *before* it even parses the body as JSON - a forged or
  missing signature gets a flat 401 and nothing is read. Also writes the port it
  picked to `.port` so other scripts on the same machine don't have to guess it.
- `feed_watcher.py`: tails Suricata's `eve.json`, remembers its read position
  (`feed_watcher_state.json`, gitignored) so restarts don't resend old data, batches
  new alerts every 2 minutes into the same `Source: ... / Window: ... / Alerts: N /
  Top signatures: ...` shape Adwoa was actually trained on (not raw per-line noise),
  signs that batch with the shared key, and posts it to `/feed`. Verdicts get
  appended to `live_feed_results.jsonl` (gitignored - real live output, not curated
  training data).

**Verified before pushing:** wrote a standalone test of the exact signature-check
function with three cases - correctly signed (accepted), signed-then-tampered body
(rejected), and signed-with-the-wrong-key (rejected) - all three behaved correctly.
This checks the cryptographic logic only; I have not yet run the full pipeline live
against real Suricata traffic on the laptop (that's the next step, and I'll report
honestly if it doesn't work end-to-end on the first try).

**Known gap, stated honestly:** this only wires in Suricata so far. Wazuh's alerts
live on the Ubuntu VM (manager), not the Windows laptop where Adwoa runs, so feeding
those in live needs either a way to read them across machines or a second watcher
script running on the VM side pointed at this same signed `/feed` endpoint over the
network - not yet built, and worth deciding deliberately (opening Adwoa's endpoint
beyond localhost raises its own questions about who else could reach it, signature or
not) rather than rushing it in.

## 2026-12-03 (Dubai time): Found and fixed a second, separate CPU-only Adwoa install

After fixing the GPU bug in `install.bat` and verifying it on the dev copy
(`Desktop\my-ai\my-ai\adwoa_app`), actually launching Adwoa the normal way —
via the Desktop shortcut — showed "No GPU found" at startup. That shortcut
points at `C:\Users\WelCome\AppData\Roaming\Adwoa`, the separate copy the
Inno Setup installer actually sets up (per `AdwoaSetup.iss`,
`DefaultDirName={userappdata}\Adwoa`). It had been installed before today's
`install.bat` fix existed, so it still had the old CPU-only torch — fixing
the dev copy never touched this one.

Fixed the same way: uninstalled torch inside that install's own venv
(`AppData\Roaming\Adwoa\.venv\Scripts\python.exe`) and reinstalled the CUDA
build directly. Confirmed `torch.cuda.is_available()` returns `True` there,
then launched Adwoa for real (not just a Python one-liner) and watched the
actual startup log: **"Loading Adwoa on cuda (torch.bfloat16)..."**, weights
loaded in 3 seconds at 111.55 it/s — versus the earlier CPU run at 51.25 it/s
over roughly 6 seconds. Real, visible speed difference, not just a flag.

**Honest gap:** This is now two separate Adwoa installs on one laptop (the
dev folder and the installed app), each with its own venv that needs fixing
independently — easy to forget the second one exists next time something
changes. Worth deciding later whether to keep both or retire the dev-folder
copy now that the installer works.

## 2026-12-03 (Dubai time): Adwoa's real install on the real laptop never actually happened before today

Goal: confirm Adwoa is actually using the laptop's RTX 5050 GPU, after
fixing the `install.bat` GPU-detection bug earlier today.

**What went wrong, and the real cause (not a guess):** Checking this
surfaced something bigger than the GPU question — there was no `.venv`
folder at all in `C:\Users\WelCome\Desktop\my-ai\my-ai\adwoa_app`. The
earlier "end-to-end test" that confirmed the GPU-detection fix worked must
have run against a different, separate test copy of the app — not this
real, synced folder. So Adwoa had never actually been installed here; there
was nothing to "fix" the torch build of, because nothing had been installed
yet.

A side issue along the way: activating a Python venv via `.venv\Scripts\activate.bat`
from an interactive PowerShell prompt does not work the way it does from a
`.bat`-launched `cmd.exe` session (like `run.bat` itself) — it spawns a
separate `cmd.exe` child process whose environment changes don't propagate
back to the parent PowerShell. A `pip install` run that way silently installs
into the system Python instead of the venv. Confirmed by checking
`pip`'s own install-path output. Worked around by calling the venv's
`python.exe` directly by full path instead of relying on activation.

**Result:** Ran `install.bat` for real in the actual app folder. GPU
detection correctly printed "NVIDIA GPU detected - installing the CUDA
build of torch" (confirming the earlier `install.bat` fix works end to end,
not just in isolation). Setup completed clean. Verified directly against
the venv's own `python.exe` (not system Python, not an assumption):
`CUDA available: True`, `Device: NVIDIA GeForce RTX 5050 Laptop GPU`.

**Honest gaps:** Worth remembering for next time on a fresh machine: always
verify by calling the venv's `python.exe` directly, not by activating in
PowerShell — that silent-wrong-Python failure mode is easy to miss since
pip still appears to succeed.

## 2026-12-03 (Dubai time): Suricata live on the real Windows laptop, watching the real Wi-Fi adapter

Goal: get network-level detection (not just Wazuh's host-level events) flowing
from the real laptop, so Adwoa eventually has live, real network traffic to
train on alongside the host telemetry.

**What went wrong, and the real causes (not guesses):**
- Installing Npcap (the packet-capture driver Suricata needs on Windows) failed
  with "Failed to release Npcap resources; files in use by: Wireshark.exe" —
  Wireshark was holding the driver open. Fixed with
  `Get-Process wireshark | Stop-Process -Force`, then the install went through.
- Edited `suricata.yaml`'s `af-packet:` section to point at the `Wi-Fi` adapter
  (took a few tries to get the line right — wrong word order, then a leftover
  trailing value, then wrong capitalization — each verified by reading the file
  back on disk with `Select-String`, not just trusting the editor). This turned
  out to be a dead end: Suricata's own `--build-info` confirms
  `AF_PACKET support: no` on Windows — that section is Linux-only. Harmless
  that it's there, but it isn't what controls the interface on this build.
- Running `suricata.exe -i Wi-Fi` consistently crashed with exit code
  `-1073741819` (0xC0000005, access violation) right as it tried to open the
  capture interface. Npcap driver health and DLLs were both confirmed fine
  (`Get-Service npcap` → Running, `wpcap.dll` present in both expected
  locations) — ruling those out pointed at the interface name itself. The
  Windows-friendly adapter name (`Wi-Fi`) is not what Npcap exposes
  internally; Suricata on Windows needs the actual Npcap device string, in the
  form `\Device\NPF_{GUID}`, where the GUID is the adapter's
  `InterfaceGuid` (from `Get-NetAdapter`).
- Once Suricata was launched as
  `.\suricata.exe -c suricata.yaml -i "\Device\NPF_{5ECA3D35-CEC0-4685-8C4C-2C8676AF71C1}"`,
  it started cleanly: "Engine started", no crash. Confirmed it was actually
  capturing real traffic (not just idling) by tailing `log\eve.json` and
  seeing live DNS events with real timestamps and real destinations, tagged
  with that same NPF device.
- Saved a small `start-suricata.ps1` script in the Suricata install folder so
  the long device-string command doesn't need to be retyped each time.

**Result:** Suricata is running on the real Windows laptop, capturing on the
real Wi-Fi adapter, logging real events to `eve.json`.

**Follow-up the same day: installed the actual Emerging Threats Open ruleset.**
`suricata-update` (Suricata's own rule-updater tool) is not reliably supported
on Windows — it's Python-based and has a known, unresolved file-locking bug on
Windows (`[Errno 13] Permission denied`) that the Suricata community itself
hasn't fixed. Rather than fight that, downloaded the ET Open ruleset directly
from `https://rules.emergingthreats.net/open/suricata-8.0.8/emerging-all.rules.tar.gz`
(exact version match on the first try) and extracted it with Windows' built-in
`tar`, avoiding the Python tool entirely. That tarball is the single-combined-file
variant (one `emerging-all.rules`, not 47 separate category files), so
`suricata.yaml`'s `rule-files:` list — which still had the 47 old filenames
from the default install, none of which existed — was rewritten to just
`- emerging-all.rules`, backing up the original file first.

Restarting Suricata with the real ruleset loaded confirmed via
`log\suricata.log`: **"1 rule files processed. 51834 rules successfully
loaded, 9 rules failed, 0 rules skipped."** The 9 failures are all the same
known, harmless cause — a handful of ET rules use a `file.magic` keyword that
needs the `libmagic` library, which this Windows build of Suricata doesn't
have compiled in. Everything else loaded clean.

**Result:** Suricata is running on the real Windows laptop, on the real Wi-Fi
adapter, with the actual Emerging Threats Open signature set loaded
(51,834 rules) — not just default decoder events. It's genuinely positioned
to raise real attack-signature alerts now, not just log traffic metadata.

**Honest gaps:** The 9 failed `file.magic` rules mean a small number of
archive-based exploit detections (zip-slip, a 7-Zip CVE) won't fire on this
build — low-impact, not a blocker. The ET ruleset will go stale over time
since there's no working auto-update path on Windows yet; re-running the same
manual download-and-swap process periodically is the fallback until/unless
`suricata-update` becomes usable here. The planned "brother's laptop attacks
this laptop" training session can now proceed with both Wazuh (host) and
Suricata (network, with real signatures) live and capturing.

## 2026-12-03 (Dubai time): Wazuh agent live on the real Windows laptop

Goal: get real endpoint telemetry flowing from the actual laptop (not just the
Kali/Ubuntu lab VMs) so Adwoa eventually has live Windows events to train on,
not just the public/lab/home datasets already in the pipeline.

**What went wrong, and the real causes (not guesses):**
- The Ubuntu manager VM wasn't running, so the dashboard (`https://192.168.56.10`)
  wouldn't load at all. Also hit a kernel `watchdog: BUG: soft lockup` on that VM
  shortly after starting it, consistent with CPU/resource contention from
  everything else running on the laptop at the same time (Adwoa's CPU install,
  VS Code, browser, other apps). Once services (`wazuh-manager`, `wazuh-dashboard`)
  were confirmed `active (running)` via `systemctl status`, the dashboard loaded fine.
- First silent-install attempt via the dashboard's "Deploy new agent" wizard
  (`msiexec.exe /i ... /q WAZUH_MANAGER=... WAZUH_AGENT_NAME=...`) failed with
  `Error 1316: The specified account already exists` and MSI return code 1603 —
  leftover debris from an earlier, never-finished install attempt through the
  separate "Wazuh Agent Manager" GUI tool (the one that showed "Auth key not
  imported"). Fixed by uninstalling the stale app entry and removing the leftover
  `ossec-agent` folders, then re-running the same install command, which this
  time returned status 0 (success).
- Confirming the install was its own small detour: assumed the Windows service
  would be named `wazuh-agent` (that's the Linux daemon name) and spent a few
  checks on a service that didn't exist by that name. The real Windows service
  name is `WazuhSvc` (display name "Wazuh"). Once `Start-Service -Name WazuhSvc`
  was run, the dashboard's Agents Summary showed `windows-laptop` as **Active**.

**Result:** `windows-laptop` now shows Active in the Wazuh dashboard. First
24-hour alert count jumped to 350 medium-severity — expected, not a compromise:
Wazuh runs an initial File Integrity Monitoring/configuration baseline scan on
first enrollment, which always produces a burst of alerts that settles down.

**Honest gaps:** Suricata not yet installed on this laptop (next step). The
planned "brother's laptop attacks this laptop" training session is still
waiting on that. Whether the one existing Kali/Ubuntu VM agent shown as
Disconnected needs re-enrolling too hasn't been checked yet.

## 2026-12-03 (Dubai time): Adwoa is now a real installable app, end to end

Renamed the adapter from `my_ai_lora` to `adwoa_lora` (code/docs only — old journal
entries below keep the old name, see the rename note in [FINETUNE.md](FINETUNE.md)).

Built a portable app around the model (`adwoa_app/`: `server.py`, `install.bat`,
`run.bat`) instead of a plain dev-only API, after realizing the actual ask was
"install Adwoa and run her on whichever machine" — not just a local test script.
Windows was silently blocking common ports (`WinError 10013` on 8000 and 8080),
so `server.py` now tries a short list of ports automatically instead of needing
one picked by hand.

Then went one step further and packaged it as a real Windows installer
(`AdwoaSetup.exe`, built with Inno Setup from `adwoa_app/installer/AdwoaSetup.iss`,
since this cloud environment can't cross-compile a Windows `.exe` itself — the
`.iss` script was written here, compiled on the laptop with Inno Setup).

**Tested today, on the real laptop, compiled and run by hand:**
- `AdwoaSetup.exe` installed cleanly to `%userappdata%\Adwoa`, no admin rights,
  created a desktop icon, and auto-ran the one-time setup.
- Setup's GPU check (`where nvidia-smi`) wrongly reported "no GPU" on this
  machine's own RTX 5050 — a real bug, not a GPU problem. Cause: Inno Setup
  runs as a 32-bit process, and 32-bit processes on 64-bit Windows get
  silently redirected away from `C:\Windows\System32\nvidia-smi.exe`. Confirmed
  with a plain `nvidia-smi` in a normal Command Prompt (shows the RTX 5050 fine,
  driver 616.56). Fixed `install.bat` to also check the Sysnative bypass path
  and the NVIDIA install folder before falling back to CPU-only torch.
- With the bug live, setup still did the right fallback thing: installed
  CPU-only torch rather than failing, and said so plainly in the console.
- Ran `run.bat` → Adwoa loaded on CPU, server started on port 8080, the web
  page served correctly, and a pasted Wazuh-style port-scan event got back a
  correct, sensible verdict: `category: port_scan`, `severity: medium`,
  right likely cause, right recommended steps, `needs_human_review: true`
  (appropriately — a port scan alone is ambiguous without more context).

**Honest gaps, not yet done:** this run used the CPU build of torch (slower
per answer) because of the GPU-detection bug above — re-running setup after
the fix should get the CUDA build instead, not yet re-verified. The installer
still needs Python already installed on the target machine and ~3GB of
internet download for the base model on first run; it's not a single
zero-dependency file yet.

## 2026-12-01 (Dubai time): Fixed the `public_train.jsonl` bug — round 4 retrain recovers the regression, and fixes the scan/brute-force confusion too

Retrained with the corrected file list from [FINETUNE.md](FINETUNE.md) ("THE FULL RETRAIN COMMAND") — the one that finally puts `public_train.jsonl` back alongside `window_train.jsonl`, the lab/home scan and DoS files, and the home normal-traffic baseline, after it had silently dropped out of the `--train` command for two rounds running (see the 1 Dec entry below for how that was found). 3,190 training examples total, 3 epochs, ~936.6 minutes (the laptop was put to sleep partway through and picked back up where it left off — it did not restart from scratch). Final train loss 0.0042, val loss 0.0059 (better than the previous best of 0.0096).

Full evaluation sweep against every test set:

| Test | Round 3/1 (broken) | Round 4/2 (fixed) |
|---|---|---|
| `public` (598 examples, single-flow format) | **65%** | **92%** |
| `window` (492 examples, grouped) | 94% | **97%** |
| `lab_scan` (6, real lab capture) | 100% | 100% |
| `svc_scan` (7, real lab capture) | **71%** | **100%** |
| `bf` (1, real lab capture) | 100% | 100% |
| `home_scan` (19, real home-network capture) | 100% | 100% |
| `home_bf` (1, real home-network capture) | 100% | 100% |
| `home_dos` (19, real home-network capture) | 100% / 95% category | **100% / 100% category** |
| `home_normal` (45, real home-network capture) | 100% | 100% |

**Two real wins, confirmed, not just hoped for:**
1. The `public` regression (98% → 85% → 65% across rounds 1-3) was traced to `public_train.jsonl` quietly dropping out of the training command — not bad data, not a new conflict with the home/lab files. Putting it back recovered 27 points (65% → 92%) in one retrain. Still short of the original 98%, which makes sense: this run also added hundreds of real lab/home examples the first run never had, so it's now a genuinely harder, more diverse mix, not the same test as round 1.
2. `svc_scan` — the exact weakness documented on 29 Nov (nmap's OS-detection repeatedly reconnecting to one open SSH port, which looked like brute force to both my model and Suricata independently) — went from 71% to **100%**. The fix wasn't a dedicated new example of that shape (that's still on the to-do list); simply having the full public dataset back in the mix during training was enough, at least for this small 7-example test.

**Nothing regressed.** Every real-lab and real-home-network score held at 100% or improved; `home_dos` even picked up its one missing point (95% → 100% category).

**Honest caveats, not smoothed over:**
- `public`'s `benign` category actually dropped a little (to 84%) even as the overall score rose sharply — the previous (broken) run wasn't a fair baseline for benign specifically, since it never saw the real public benign examples properly either. `web_sqli` shows 0%, but that's 1 wrong answer out of only 3 examples, not a real signal.
- These are still the small real-capture test sets (1 to 45 examples each) — a rough guide, not a final score, same caveat as every round before this one.
- Formal write-up of the attack chain these lab/home test sets came from is in [INCIDENT_REPORTS.md](INCIDENT_REPORTS.md).

**Next:** retry the Suricata/Wazuh log pull for the 30 Nov session (never completed — see incident reports' "open items"), decide on a deliberate sampling strategy for the DoS training data instead of whatever subsampling happened implicitly, and add the dedicated "scan settling on one open port" example type that's been on the list since 29 Nov.

## 2026-11-29 (22:10): Real service/OS scan (nmap -sV -A): the AI's weakest real result so far, and why

Ran `nmap -sV -A` from Kali against my own Ubuntu server (OpenSSH 9.6p1, and port 443 fingerprinted as the Wazuh dashboard via an `osd-name` header). Key finding: `-sV -A` first runs a full ~1000-port SYN scan (same shape as my earlier plain scan) before probing the 2 ports it found open, so most of the 1,181-connection capture still looks like a plain scan. AI result on 24 real groups: verdict 88%, category 79%, review flag 88% — the weakest real-lab number yet, and reported as such. The 5 wrong answers: 3 missed the scan entirely (called it normal traffic), 2 called it SSH brute force instead of port scan, because nmap's OS-detection repeatedly reconnects to the one open SSH port, which looks like password guessing in the flow statistics. Suricata made the same mistake independently (27 "SSH Scan OUTBOUND" alerts on this one scan), so this is a real, shared blind spot, not just my model's. Full write-up: [docs/LAB_SERVICE_SCAN.md](LAB_SERVICE_SCAN.md), [docs/EVALUATION_svc.md](EVALUATION_svc.md). Next: add training examples of "repeated connections to one already-open port" as its own shape, distinct from both port scan and brute force.

## 2026-11-29 (21:45): Real SSH brute force caught by all three tools; AI classified it right (1 example)

I ran a password-guessing attack with hydra from my own Kali against a throwaway account on my own Ubuntu server, then removed the account. All three tools caught it: auth.log and Wazuh logged every failed attempt and the final success; Suricata fired "ET SCAN Potential SSH Scan OUTBOUND" 9 times; Wireshark showed 2 back-to-back encrypted connections with the `libssh` client banner (hydra's library, not a human's OpenSSH). The capture had only 2 connections, not 8, because SSH limits password tries per connection. The AI, never shown this capture, answered correctly: suspicious / brute_force / high / needs review. Two honest limits: it is 1 example (a demonstration, not a statistic), and the model's summary text was the generic "short connections" phrase while the real capture was a few long connections. Full write-up with exact findings: [docs/LAB_SSH_BRUTEFORCE.md](LAB_SSH_BRUTEFORCE.md), [docs/EVALUATION_bf.md](EVALUATION_bf.md).

## 2026-11-29 (19:50): The AI recognised the real lab scan: 20 of 20, with limits

The model (never shown this capture) was tested on the 20 groups made from my real SYN scan: valid JSON, verdict, category and review flag all 20/20. Limits: all 20 groups come from one scan, the test has attacks only (no normal traffic, so no false-alarm check), and a SYN scan is the easiest pattern. It shows the model carries over from the public data to my own lab for this attack type, nothing more. Details: [docs/LAB_SYN_SCAN.md](LAB_SYN_SCAN.md), [docs/EVALUATION_lab.md](EVALUATION_lab.md). Next: SSH password-guessing and service scans, plus normal lab traffic as a false-alarm test.

## 2026-11-29 (18:20): Real SYN scan captured; Wireshark and Suricata both saw it

Kali scanned my own Ubuntu server with `nmap -sS`. Capture taken inside Ubuntu with tcpdump (Wireshark on the Windows host does not see VM-to-VM traffic). 1,000 connections to 1,000 different ports, none with data; port 22 answered and Kali hung up (half-open scan). Suricata raised public-rule alerts (NMAP OS detection probe, database, VNC and SSH port probes) and my own rule "LAB Possible SYN port scan" fired at 14:06:02 UTC. New script `lab_pcap_window.py` turns a real capture into test examples (20 groups of 50 connections). Details and exact counts: [docs/LAB_SYN_SCAN.md](LAB_SYN_SCAN.md). The AI's result on them is in the 19:50 entry above.

## 2026-11-29 (17:15): Grouped connections fix most false alarms

**Fix.** The single-flow files could not show context, so I switched to the larger `GeneratedLabelledFlows` files (they have source address and time) and wrote `make_window_dataset.py`: one example = 50 connections in a row from one source address, described by counts (connections, different destinations and ports, share with no data, average length, flags). Addresses are hidden so the model learns behaviour, not the dataset's attacker addresses. My first version grouped by minute and gave too few attack examples (a port scan lasts only a few minutes); grouping by 50 connections fixed that. My earlier choice of the single-flow `MachineLearningCSV` file as the first download was a mistake: I knew it had no addresses or times and should have sent you to this file first.

**Training.** Own lab data 144 + window data 1,298 = 1,442 training examples, 147 validation, 3 epochs. Validation loss 0.0383, 0.0117, 0.0082. Still one model (one adapter).

| Test | Result |
|---|---|
| Grouped public test (492 groups): attacks | **100% correct verdict** for port scan, SSH and FTP brute force, DoS (all four kinds), DDoS |
| Same test: normal traffic (300 groups) | **88%**, up from 70% with single flows |
| Own lab test (24 examples) | verdict **96%**, review flag **96%**, category 88% (v1: 67%, 79%, 83%) |

Reports: [EVALUATION_window.md](EVALUATION_window.md), [EVALUATION_own3.md](EVALUATION_own3.md).

**Still wrong:** 41 answers out of 492 (36 are normal traffic flagged as attacks: 19 as port scan, 11 as botnet, 7 as DoS). The typical case is one source talking to one server on 50 different high ports with real data going both ways (for example passive file transfers). A real scan carries no data, so more examples of this normal pattern should fix it.

**Limits.** Botnet, web attacks, Heartbleed and infiltration are too rare to be in the test split, so there is no honest score for them yet. The test set is still easier than a brand-new network: all of it comes from one lab network and one week. The real test is my own lab attacks (Wireshark session, next).

**Next:** lab attack session with Wireshark (SYN scan, service scan, SSH guessing), feed those real alerts back as examples, then re-test.

## 2026-11-29 (16:10): Why normal traffic is flagged: the flows really look alike

Read the 110 wrong answers from the second public run (89 of them are normal flows). What the model got wrong:
- 49 normal flows called `port_scan`: tiny flows of 2 packets and 0 bytes. A PortScan flow in this dataset looks exactly the same, so one flow on its own cannot tell them apart.
- 23 normal flows called `dos` and 7 `web_attack`: ordinary short HTTP requests on port 80 that resemble the HULK web flood.
- Attack mix-ups are inside the same family (web brute force / XSS / SQL injection called `dos`), and 7 botnet flows called `port_scan`.

**Conclusion:** this is a limit of the input, not of the training. The `MachineLearningCSV` files describe each flow alone, with no addresses or time, so "one source touched 500 ports in 5 seconds" (what makes a real scan obvious, and what my Suricata and Wazuh windows already capture) cannot be seen. More normal examples cannot fix that.

**Options:** (A) use the larger `GeneratedLabelledFlows` files, which include source address and time, and build windowed examples ("this source made N connections to M ports in 10 seconds") so the model sees context; (B) keep the current model as a triage tool that errs towards "review". Plan: A, after the lab attack session.

## 2026-11-29 (15:30): Retrained with more normal traffic: attacks still caught, false alarms not fixed

Retrained (34.0 minutes, train loss 0.0100, validation loss 0.0113) with 600 normal-traffic training examples instead of 80, then re-tested on a bigger public test set (598 flows, 300 of them normal). Reports: [EVALUATION_public2.md](EVALUATION_public2.md), [EVALUATION_own2.md](EVALUATION_own2.md).

| Test | Result |
|---|---|
| Public, attacks | every attack type still gets the right verdict (botnet 96%) |
| Public, normal traffic | **70% correct (210 of 300)**, was 73% on only 26. More normal data did not fix it |
| DDoS category | 4% to 100% after merging DDoS into `dos` |
| Own lab test | verdict 79% to **88%**, review flag 83% to **96%**; harmless package-install bursts 0/3 to 3/3 |

**Conclusion:** the model reliably catches attacks but wrongly flags about 30% of normal flows. Adding examples alone does not solve it. Next step is to read the wrong answers (`evaluate.py` now saves them to `data/finetune/errors*.jsonl`) and find out which normal flows it confuses, then decide: better flow features, a small classifier feeding a score into the prompt (fallback from the plan), or both.

## 2026-11-29 (afternoon): First model trained on public + own data

**Training (mixed, still one model):** `py finetune.py --train train.jsonl public_train.jsonl --val val.jsonl public_val.jsonl`. About 1,000 training examples (own 144 + CIC-IDS2017 flows, 80 per attack type, 80 benign), 3 epochs, 21.9 minutes, GPU memory peak 5.1 GB. Train loss 0.0183, validation loss 0.0167. Reports: [EVALUATION_public.md](EVALUATION_public.md) and [EVALUATION_own.md](EVALUATION_own.md).

| Test set | Verdict | Category | Review flag |
|---|---|---|---|
| Own lab (24, same as v1) v1 | 67% | 83% | 79% |
| Own lab (24) now | **79%** | **96%** | **83%** |
| Public CIC-IDS2017 (324) | **98%** | 80% | 98% |

**What the public result hides.** 92% of that test set is attacks, so 98% flatters it. Every attack type gets the right verdict (100%), but normal traffic is only **73% correct (19 of 26)**: about 1 in 4 normal flows is wrongly flagged. On a real network, where nearly everything is normal, that would bury the analyst in false alarms. The same weakness shows on my own data: `package_burst_benign` (a harmless software update) is still 0 of 3. The model leans toward "review" when unsure, which is the safe direction for a SOC, but too noisy to use.

**Other findings:**
- DDoS category was 4% correct because one flow cannot show whether an attack is one machine or many, so it says "dos". This is a labeling problem; DDoS is now merged into the `dos` category.
- SQL injection category 0%, but only 3 test and 14 training examples, so it means little.
- Several categories 69-88% (slowloris, web attacks): small mix-ups inside the same family.
- Blocks of neighbouring flows are near-copies, so these public numbers are still easier than a brand-new network. The honest test is my own lab attacks (Wireshark session at 4 PM).

**Tooling fixes:** `evaluate.py` took almost 2 hours with no output and I could not tell if it was stuck. Rewrote it with batched answers, the adapter merged in, a live progress counter and `--limit`. The full 324-flow test now takes a few minutes.

**Next:** retrain with many more normal-traffic examples (600 training, 300 test) to bring false alarms down, then re-test both sets; then the lab attack session.

## 2026-11-29 (11:00): CIC-IDS2017 downloaded, converter written

Downloaded `MachineLearningCSV` (8 day-by-day CSV files, about 1 GB, from the official Canadian Institute for Cybersecurity page) to the laptop's Downloads folder. It stays out of the project folder and out of Git. Windows saved it inside a folder named `MachineLearningCSV.md5`; the name is odd but all 8 files are inside, so I skipped the checksum.

**What is in it (my own count over all 8 files):**

| Label | Flows | Label | Flows |
|---|---|---|---|
| BENIGN | 2,273,097 | DoS slowloris | 5,796 |
| DoS Hulk | 231,073 | DoS Slowhttptest | 5,499 |
| PortScan | 158,930 | Bot | 1,966 |
| DDoS | 128,027 | Web Attack Brute Force | 1,507 |
| DoS GoldenEye | 10,293 | Web Attack XSS | 652 |
| FTP-Patator | 7,938 | Infiltration | 36 |
| SSH-Patator | 5,897 | Web Attack Sql Injection | 21 |
| | | Heartbleed | 11 |

Very unbalanced (80% benign, some attacks have only a handful of flows), so the converter samples a fixed number per label instead of using everything.

**New script `make_public_dataset.py`.** Reads the CSVs one row at a time, turns each flow into a plain-text description (destination port, duration, packets and bytes each way, rates, TCP flag counts, window sizes) with the label hidden, and writes the answer in the same JSON format as the rest of the project. Verdict and category come from the dataset label. Output: `data/finetune/public_train.jsonl`, `public_val.jsonl`, `public_test.jsonl` (gitignored). Tested on fake data first; not yet run on the real files.

**Honest limits written into the script:** neighbouring flows in a file are near-copies, so the split is done in blocks of 100 rows rather than row by row, which still scores easier than a new network. This file has no IP addresses or timestamps. The summaries and fix steps per attack type are hand-written by me, not taken from the dataset. The flow description is a different format from my Wazuh and Suricata prompts, so the model is learning several input types; the lab-attack test later will show how well it carries over.

**`finetune.py` and `evaluate.py` updated.** `finetune.py --train a.jsonl b.jsonl` mixes own lab data and public data into the one model. `evaluate.py --test file --tag name` writes a separate report (for example `EVALUATION_public.md`) so public-test and own-lab results are never mixed.

**Credit:** Sharafaldin, Habibi Lashkari, Ghorbani, "Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization", ICISSP 2018.

**Next:** run the converter on the laptop, train on own + public data, evaluate on the public test set and report per attack type (recall and false positives), then the Wireshark-documented lab attacks at 4 PM.

## 2026-11-29 (late morning): Decision to train on public attack data

I can only attack machines I own, and my lab has two of them, so it cannot show what real traffic looks like. New plan, written in [PUBLIC_DATA_PLAN.md](PUBLIC_DATA_PLAN.md): train the one model on public labeled datasets (CIC-IDS2017 first, UNSW-NB15 second), then run attacks myself in the lab and report accuracy on those separately as the honest real-world test. Then a Wireshark-documented practice session of real attacks in the lab: SYN scan, service scan, SSH password guessing. A 95% target is realistic on the public test set; on my own attacks it will start lower, and I will report both numbers.

## 2026-11-29 (midday): First fine-tuned model and first before/after result

**Training (`py finetune.py`)**: Qwen2.5-1.5B-Instruct + LoRA (rank 16, learning rate 0.0002, 3 epochs, 144 training and 20 validation examples). Took 2.7 minutes on the RTX 5050, GPU memory peak 5.1 GB.

| Epoch | Train loss | Validation loss |
|---|---|---|
| 1 | 1.081 | 0.686 |
| 2 | 0.453 | 0.262 |
| 3 | 0.237 | 0.190 |

Both losses fell every epoch and validation tracked training, so there is no sign of memorising yet. Adapter saved to `model/my_ai_lora` (about 74 MB, kept local).

**Evaluation on 24 held-out test examples** ([untuned](EVALUATION_BASE.md), [tuned](EVALUATION.md)):

| Measure | Untuned Qwen | My fine-tuned model |
|---|---|---|
| Valid JSON | 100% | 100% |
| Verdict correct (normal / review / suspicious) | 29% | **67%** |
| Category correct | 25% | **83%** |
| "Needs human review" flag correct | 46% | **79%** |

**What this shows:** training moved the model from guessing to mostly right on this lab's alert types. Perfect on `real_window` (7 of 7), `new_user_sudo` and `ssh_bruteforce_fail`.

**What it does not show (honest limits)**
- Only 24 test examples, 1 to 3 per group, so each wrong answer moves a number a lot.
- `real_window` labels were produced by simple rules over the same features that appear in the prompt, so a high score there partly means "it learned my rules".
- Synthetic test examples are variations of the same templates as training, so they flatter the model.
- Still wrong: `package_burst_benign` verdict (0 of 3: category right, but verdict and review flag wrong), `agent_stopped` verdict, `sudo_failures` verdict, and the one `real_suricata` test example (verdict).
- Smoke-test loss numbers earlier were only a pipeline check.

**Next:** read the wrong answers one by one (fix labels or add examples), add SSH brute-force data that goes through Wazuh and Suricata, retrain as version 2 and compare against these numbers.

## 2026-11-29 (morning): Updates, first Kali scan and getting Suricata to alert

**1. Updated both VMs.** Took VirtualBox snapshots first (`before-update-29nov`). Wazuh packages were put on hold (`apt-mark hold`) so an upgrade cannot break the version match between manager, indexer, dashboard and filebeat.
- Ubuntu: already fully up to date. Updated the Suricata rules with `suricata-update`, restarted Suricata, status `active (running)`.
- Kali: `apt full-upgrade` downloaded 171 MB. A few files failed with `403 Forbidden` from two mirror servers (a mirror problem, not a Kali problem). Fixed by rerunning `apt update` and `full-upgrade --fix-missing`, then rebooted.

**2. Network check.** Kali has `eth0` 10.0.2.15 (NAT) and `eth1` 192.168.56.101 (host-only, same network as Ubuntu's `enp0s8`). Kali's clock is on UTC-5, so its timestamps differ from the other machines. To fix so timelines line up.

**3. First scan from Kali against my own lab:** `nmap -sS -p 1-1000 192.168.56.10`. Result: port 22 (SSH) and 443 (Wazuh dashboard) open, 998 closed. Suricata logged flow records for it (`src_ip 192.168.56.101`) but **raised no alert**.

**4. Finding: why no alert.**
- `HOME_NET` was `[192.168.0.0/16,10.0.0.0/8,172.16.0.0/12]` and `EXTERNAL_NET` was `!$HOME_NET`. Kali is inside `HOME_NET`, so rules that expect an outside attacker skip it.
- Changed `EXTERNAL_NET` to `"any"` (backup kept as `suricata.yaml.bak`) and restarted. A repeat scan still raised no alert, so the built-in rules do not flag a plain, quick SYN scan.
- **Lesson:** a working sensor and loaded rules (53,530) do not guarantee detection. Detection depends on the network variables and on which rules match the behaviour.

**5. First real Suricata alerts.** `ET INFO Possible Kali Linux hostname in DHCP Request Packet` (twice, at boot of Kali). Informational and benign: it is my own lab machine announcing its name. Label for the dataset: benign/informational. Good example for teaching the model that not every alert is an attack.

**6. Custom rule works (first detected attack).** Wrote a local rule that alerts when one source sends 20 or more SYN packets within 5 seconds (`sid:1000001`) and loaded it from `local.rules` (Suricata then reported 2 rule files and 53,554 rules, 0 failed). Rescanning from Kali with `nmap -sS -p 1-1000 192.168.56.10` produced the alert **"LAB Possible SYN port scan"** with source 192.168.56.101 at 05:21:57 UTC. This is the first labeled attack in the lab: port scan, source Kali, target the Ubuntu server.
- **Lesson:** off-the-shelf rules missed a plain SYN scan. Writing a rule for the behaviour I care about fixed it. This is detection engineering, the same work a SOC does when tuning.
- Rule saved in the portfolio repo: `labs/home-soc-lab/suricata/local.rules`.

**7. Dataset version 2.** Copied the real alert to my laptop (`data/raw/scan_alert.json`, lab IPs only) and rebuilt the dataset (188 examples). The Suricata prompt layout now uses the real `eve.json` fields instead of my earlier guess, the synthetic port-scan examples use it too, and two real Suricata alerts were added: the Kali port scan (suspicious, network_scan) and the Kali DHCP hostname alert (normal, informational).

**8. Service scan from Kali.** `nmap -sV -A 192.168.56.10` (service and OS detection with scripts). Built-in Suricata rules caught this noisier scan, from source 192.168.56.101:
- `ET SCAN Potential SSH Scan OUTBOUND` (05:34:58 UTC): nmap probing the SSH service. "OUTBOUND" is only the rule's wording, because Kali sits inside HOME_NET.
- `SURICATA HTTP invalid content length field in request` (05:35:04 UTC): a malformed web request from nmap's scripts, flagged by Suricata's own decoder.
- **Comparison:** the quiet SYN scan needed my custom rule, the noisy scan was caught by default rules. Both are labeled attacks (reconnaissance) for the dataset. Next: save these two alerts in full and add them as real examples.

**9. GPU confirmed.** `nvidia-smi` reports an **NVIDIA GeForce RTX 5050 Laptop GPU, 8151 MiB, driver 616.56**, with 696 MiB in use by Windows and apps. It is a new Blackwell card, so PyTorch must be a CUDA 12.8+ build (`cu128`). My first guide said `cu124`, which would not have worked; fixed in `docs/FINETUNE.md`, with a real GPU compute test in step 2. 8 GB is still enough for LoRA on a 1.5B model.

**10. Training software installed.** PyTorch 2.11.0+cu128 passes a real compute test on the RTX 5050 (`True`, capability (12, 0)). Installed transformers 5.24.1, peft 0.22.0 and accelerate 1.16.0 (Python 3.14). Transformers 5 renamed the model-loading option `torch_dtype` to `dtype`, so `finetune.py` and `evaluate.py` were updated. Not yet run end to end: the smoke test is next.

**11. Fine-tuning smoke test passed (first run on the laptop).** `py finetune.py --smoke` downloaded Qwen2.5-1.5B-Instruct (about 3 GB), loaded it on the RTX 5050 in bfloat16, attached the LoRA adapter (18,464,768 trainable parameters, 1.18% of 1,562,179,072) and trained 1 step on 8 examples: train loss 1.3752, validation loss 1.2912, GPU memory peak 4.7 GB of 8 GB, about 0.1 minutes. The adapter saved to `model/my_ai_lora`. This only proves the pipeline works; the numbers mean nothing yet. A harmless Hugging Face warning about symlinks on Windows and a deprecation warning for `gradient_checkpointing_enable` appeared.

**Next:** the real run (`py finetune.py`: 3 epochs over the 144 training examples), then `py evaluate.py --base` and `py evaluate.py` to compare the untuned and tuned model on the held-out test examples.

**Open**
- [x] Custom-rule test: alert raised on the Kali scan
- [x] Real alert saved and the dataset uses the real Suricata format
- [ ] Run `nmap -sV -A` and an SSH password-guessing test, then label the alerts
- [ ] Set Kali's time zone to match the others
- [x] GPU checked (RTX 5050, 8 GB)
- [x] CUDA PyTorch installed, smoke test passed
- [x] Real fine-tune and before/after evaluation (v1)
- [x] CIC-IDS2017 downloaded and converter written
- [x] Run the converter, train on own + public data, evaluate (public test and own lab attacks separately)
- [x] Cut false alarms on normal traffic: grouped connections (normal 70% to 88%, attacks 100%)
- [ ] Lab attack session with Wireshark, add real examples, re-test
- [ ] Review wrong answers, add more attack data, retrain as v2
- [ ] Confirm whether the 9 Nov failed logins were my own wrong passwords

## 2026-11-28 (late night, part 2): Fine-tuning scripts written

**Goal:** have everything ready to train the one model as soon as the laptop is free.

**What was built**
- `finetune.py`: LoRA fine-tuning of Qwen2.5-1.5B-Instruct. The loss counts only the assistant's JSON answer, not the question. It evaluates on the validation set each epoch and keeps the best adapter in `model/my_ai_lora/`. It uses bf16 when the GPU supports it, gradient checkpointing and a small batch to stay inside 8 GB. A `--smoke` flag runs a tiny test first.
- `evaluate.py`: runs the model on the held-out test examples and reports valid-JSON rate and how often verdict, category and the human-review flag match the reference. `--base` gives the untuned baseline for a before/after comparison.
- `docs/FINETUNE.md`: step-by-step Windows instructions and a troubleshooting table.

**Checked here:** both scripts compile, and the answer-only masking was tested with a stand-in tokenizer. **Not yet checked:** the real run. This workspace has no GPU and cannot reach Hugging Face, so the first real test happens on the laptop.

**Decision:** `train.py` stays only as a small helper (its baseline score is one line in the model's input). The single model is the fine-tuned one.

**Next:** run `nvidia-smi`, install CUDA PyTorch, run the smoke test, then the real training and evaluation.

## 2026-11-28 (end of day): Checking that Suricata can raise alerts

**Goal:** find out why Suricata had logged zero alerts, before generating attack data.

**What I checked on the Ubuntu server**
- Network adapters: `enp0s3` is NAT (10.0.2.15) and `enp0s8` is host-only (192.168.56.10). Suricata watches `enp0s8`, so SSH over the NAT adapter is not seen by it.
- Rules: `/var/lib/suricata/rules/suricata.rules` is about 46 MB.
- Startup log: "53530 rules successfully loaded, 0 rules failed" (latest load 28 Nov 16:30). One old error from 21 Nov (thread failed to start) came from before it was pointed at the right adapter.

**Conclusion:** Suricata is healthy. Zero alerts means the traffic on the host-only network has been benign, not that detection is broken.

**Test planned for next session (own lab only)**
1. Ubuntu: `sudo tail -f /var/log/suricata/fast.log`
2. Kali: `ip -br a` (confirm a 192.168.56.x address), then `nmap -sS -p 1-1000 192.168.56.10` and `nmap -sV -A 192.168.56.10`
3. Save the resulting alerts as the first labeled attack data (label: port scan) and replace the guessed Suricata format in the dataset with the real one.

**Still open**
- [ ] Kali scan results and screenshots
- [ ] `nvidia-smi` output, then write the LoRA training script
- [ ] Confirm whether the 9 Nov failed logins (7 in 10 minutes) were my own wrong passwords

## 2026-11-28 (late night): Fine-tuning plan and first dataset

### Decision
Fine-tune a small open language model as **the one model**. Chosen base: **Qwen2.5-1.5B-Instruct** (Apache 2.0 license), trained with **LoRA** so it fits my laptop.

### Hardware check
- Laptop: NVIDIA GeForce RTX with **8 GB dedicated GPU memory**, 31 GB RAM, AMD CPU with 8 cores and 16 threads.
- 8 GB is enough for LoRA on a 1.5B model. Training runs locally. I close the VirtualBox VMs first, because they were using 87% of RAM.
- The cloud workspace has no GPU and cannot download models, so it only prepares data and code.

### What I built
- `make_dataset.py` turns my Wazuh alerts into **186 training examples** (143 train, 20 validation, 23 test). Details and weaknesses are in [DATASET.md](DATASET.md).

### Lessons learned
- A small dataset teaches format, not judgment. Real attack data from Kali is the next priority.
- Synthetic examples are useful placeholders, but test results must be judged on real examples first.

### Next steps
- [ ] Write the LoRA training script and run it locally
- [ ] Measure it on the held-out real test examples, and keep a record of wrong answers
- [ ] Generate real labeled attacks from Kali and add them to the dataset
- [ ] Add real Suricata `eve.json` alerts
- [ ] Merge the training into `train.py` so there is still one model and one command

---

## 2026-11-28 (night): One model, one training script

### Decision
Keep **one** model, not two. The tiny chatbot from the first lesson (32 example sentences) did its job: it taught me the *add examples, retrain, test* loop. It is now retired (still in the Git history). The project has one trained model, `model/my_ai.joblib`, and one command to train it: `py train.py`.

### What changed
- `train.py` is the only training entry point. It reads the Wazuh export, labels the alerts, and trains the model.
- `features.py` holds the shared labeling and windowing code. `score.py` runs the saved model on a new export without retraining.
- Removed the old intent chatbot (`chat.py`, `training_data.csv`) and the separate `build_baseline.py`.

### Why
Two models means two things to train, test, document and deploy. One model keeps the project simple and is easier to move to my own server and put behind an API later. As new labeled data arrives (attacks from Kali, Suricata alerts), it gets retrained in the same place.

### Honest limit
Different data types (log alerts, network flows, phishing text) usually need different feature code. The plan is one model and one training command, with the feature code growing inside it. If a data type ever needs its own model, I will document why.

---

## 2026-11-28 (evening): Full Wazuh export, labeling and first baseline

### What I did
1. Exported all alerts from the Wazuh dashboard (Threat Hunting > Events, last 90 days): **1,065 alerts** from 30 Oct to 28 Nov, from two agents (`ubuntu-soc-server` and `kali-soc-agent`).
2. Wrote the training script. It auto-labels every alert into a category (rule-based, so a person can review it), counts alerts per agent per 10-minute window, and trains an **Isolation Forest** so unusual windows stand out.
3. Generated [BASELINE_FINDINGS.md](BASELINE_FINDINGS.md) from the data.

### Findings
- 44% of alerts are **config assessment** (Wazuh SCA, CIS benchmark checks), 24% are **package changes** (dpkg), 16% are login sessions opening and closing. Together that is most of the noise in a quiet lab.
- **52 authentication failures** in total. The most in any 10-minute window was 7, so no brute-force pattern.
- **0 alerts at level 12 or above.** Two level 8 alerts: a new user and a new group on 30 Oct (rules 5901 and 5902).
- The model flagged 4 of 63 windows as unusual: the first configuration scan on `ubuntu-soc-server` (30 Oct), the Suricata installation (21 Nov, 201 package alerts in 10 minutes), a small burst of session alerts (30 Oct, evening), and **7 failed logins in 10 minutes on 9 Nov**. That last one is the closest thing to an attack pattern in the data, but it is most likely my own wrong passwords during lab setup (to confirm). The first three are benign lab activity.

### Lessons learned
- **Unusual is not the same as malicious.** An anomaly model only knows what is normal for this lab. Every flag needs an analyst to check it. This is why the project keeps a human in the loop.
- Auto-labeling by rule ID is a good first pass, but a model trained on those labels only learns the rules. The real value comes from patterns across time, such as many failures in a short window.
- This data has no attacks in it yet, so the next step is to create labeled attacks in the lab.

### Next steps
- [ ] Generate labeled attack data from Kali against my own lab (SSH brute force, port scan) and check which alerts appear
- [ ] Add Suricata `eve.json` alerts to the same pipeline
- [ ] Add features that matter for attacks: failed logins per user per minute, new source IPs, commands run as root
- [ ] Phishing and smishing detector using public datasets

---

## 2026-11-28 (morning): Project start

### What I did
1. **Stage 1: first AI model.** Trained a tiny text classifier on 32 example sentences using scikit-learn
   (TF-IDF + logistic regression). It recognizes greetings, goodbyes, thanks and simple questions.
   Goal: understand the loop of *add examples, retrain, test*.
2. **Set the real goal.** Build a blue team assistant that reads Wazuh, Suricata and Wireshark data,
   detects phishing and smishing, and suggests fixes for a human to review.
3. **Lab check.** Wazuh already runs on an Ubuntu VM in VirtualBox. A Kali VM is available for generating test traffic.
4. **Stage 3a: Wazuh alert reader.** Wrote `read_wazuh.py`. It reads `alerts.json`, extracts key fields
   (rule ID, level, description, groups, MITRE ID and tactic, users, command) and saves a CSV with an empty `label` column.
5. **Connected Windows to the VM.** Set up a NAT port forward (host 2222 to guest 22) and copied
   `alerts.json` to my laptop with `scp`.

### Findings
- Wazuh dashboard (last 90 days): **1,053 alerts**, 52 authentication failures, 83 authentication successes, **0 alerts at level 12 or above**.
- The local log files only reach back to 9 November. The reader found 100 alerts: 63 at level 3, 7 at level 4, 30 at level 5.
- Most alerts are normal lab activity (sudo, sessions opening and closing, Wazuh starting) and failed logins.
- The same alert can be harmless or dangerous depending on context. Example: `sudo systemctl enable --now ssh`
  triggered "Successful sudo to ROOT" (rule 5402, MITRE T1548.003). It was my own admin work, not an attack.
- A model trained only on this data learns what *normal* looks like in this lab. To detect attacks it needs labeled attack data.

### Troubleshooting log
| Problem | Cause | Fix |
|---|---|---|
| VS Code showed a file picker, not a folder picker | Used Open File | Used File > Open Folder |
| `python` could not find installed packages | `pip` and `python` pointed to different Python installs | Used the `py` launcher |
| Commands failed with "not found" | Typos (`trian.py`, missing space, `127.0.01`) | Read the error text, copy commands instead of retyping |
| Could not paste into the Ubuntu console | Text-only server console, shared clipboard does not apply | Connected from Windows with SSH through a NAT port forward |
| `Permission denied` reading `alerts.json` | File belongs to the Wazuh user | `sudo cp` to my home folder, `sudo chown`, then `scp` |
| `soft lockup` and `rcu stall` messages in the VM | VM short on CPU and RAM | Plan: give the VM more RAM and CPU, stop the Kali VM while Wazuh runs |
| Only 100 alerts in local files vs 1,053 on the dashboard | Older alert files were rotated away | Export the history from the dashboard Events tab |

### Lessons learned
- A tiny dataset gives low confidence. More and better examples fix that.
- Wazuh rules already classify alerts. The AI adds value by combining alerts into patterns (for example many failed logins in one minute) and explaining them.
- Keep real logs out of Git. Publish only sanitized samples.

### Next steps
- [ ] Export the full alert history from the dashboard and update the reader for the new columns
- [ ] Auto-label alerts and add features (failed logins per minute per user)
- [ ] Train the first security model and measure its accuracy
- [ ] Generate labeled attack data from Kali against my own lab (port scan, SSH brute force)
- [ ] Add Suricata to the lab
- [ ] Build the phishing and smishing detector using public datasets
