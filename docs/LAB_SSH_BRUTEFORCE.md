# Lab test: a real SSH password-guessing attack, seen by Wireshark, Suricata and Wazuh

29 Nov 2026. Only facts I checked myself on my own lab are listed here.

## What I did
On my own Ubuntu server (`192.168.56.10`) I made a throwaway test account `bf-test` with a deliberately weak password, only for this test. From my own Kali VM (`192.168.56.101`) I ran a password-guessing attack against it over SSH with hydra, using a list of 8 passwords (the real one in position 6). The account was removed afterwards. No other machine was touched.

Command (Kali): `hydra -l bf-test -P ~/bf_passwords.txt -t 1 -W 2 ssh://192.168.56.10`

## 1. The attack
- hydra ran 12:12:27 to 12:12:53 UTC, 8 login tries, one at a time.
- It found the password (`hunter2`) and reported "1 valid password found".

## 2. What the server's own logs showed (`/var/log/auth.log`)
- Several "Failed password for bf-test from 192.168.56.101" lines, then "Accepted password for bf-test ... port 49842" at 17:12:53 (local time, = 13:12 UTC... the server clock and the hydra clock differ by timezone; both point to the same attack).
- One "Disconnected from authenticating user bf-test ... [preauth]" line: the SSH server cut the first connection off after its built-in limit of password tries per connection.

## 3. What tcpdump + Wireshark showed (`bf_capture.pcap`, 144 KB, 590 packets)
- Only **2 TCP connections** on port 22, not 8. SSH limits how many passwords may be tried inside one connection (MaxAuthTries, usually 6), so hydra used one connection for the first batch of guesses, was disconnected, then opened a second connection and succeeded. This is why a brute force looks like a few connections, not one per guess.
- Each connection: TCP handshake, then `Client: Protocol (SSH-2.0-libssh_0.12.2)`. A normal person's client shows as `OpenSSH`; `libssh` is the library hydra uses, so the client banner itself is a hint that a tool, not a person, is connecting.
- After the key exchange every packet is `Encrypted packet`: the passwords themselves cannot be read on the wire. That is SSH encryption working correctly.
- The second connection (source port 49842) opens about 0.2 s after the first one (49830) closes: back-to-back connections, the shape of an automated tool.

**So a packet capture alone proves a connection happened and that the client was an automated SSH library, but not what was tried.** To see the guessing you need the server logs or an IDS watching the behaviour.

## 4. What Suricata said (`/var/log/suricata/eve.json`)
Alerts from `192.168.56.101` (counts over the whole log):

| Alerts | Signature |
|---|---|
| 9 | ET SCAN Potential SSH Scan OUTBOUND |

The rule fired, so Suricata caught the SSH attack. Note the name says **OUTBOUND**: this rule is written for traffic leaving a network, but here it matched traffic arriving at my server. Worth knowing, because on a real network the direction in the alert name would be misleading. (The port-scan alerts and my own "LAB Possible SYN port scan" rule are from the earlier test, see [LAB_SYN_SCAN.md](LAB_SYN_SCAN.md).)

## 5. What Wazuh said (`/var/ossec/logs/alerts/alerts.log`)
Wazuh logged every attempt tagged `User: bf-test`: each "Failed password ... from 192.168.56.101", the final "Accepted password", and the session opening and closing. So Wazuh caught the attack attempt by attempt.

## 6. The AI's answer on the real attack
The one model (base + adapter, never shown this capture) was tested on the capture turned into one grouped example by `lab_pcap_window.py` (`--label SSH-Patator --min-flows 2`). Result ([EVALUATION_bf.md](EVALUATION_bf.md)):

| Test | Examples | Valid JSON | Verdict correct | Category correct | Review flag correct |
|---|---|---|---|---|---|
| Real SSH brute force | 1 | 100% | 100% | 100% | 100% |

The model answered: verdict **suspicious**, category **brute_force**, severity **high**, needs human review **yes**. Correct.

**How much this proves (limits):**
- This is **one example from one attack**, far less than a statistic. It is a demonstration that the model gives the right answer on a real capture of my own, not a measured accuracy.
- The model's **summary text was its generic training phrase, "Repeated short connections to SSH"**, but the real capture was 2 longer connections (about 14 s each), not short ones. So the classification was right while the explanation text did not match the real shape. A fairer summary would mention few long connections to one SSH port with data both ways. Something to improve.
- The model has never been trained on real lab captures, only on the public CIC-IDS2017 data, so this also shows the public training carries over to a real SSH attack on my own network for this attack type.

## Cleanup
The `bf-test` account was removed (`deluser --remove-home bf-test`). The raw capture stays local (gitignored `data/` folder); only findings are published.
