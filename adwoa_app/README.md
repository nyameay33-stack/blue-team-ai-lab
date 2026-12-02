# Adwoa — install and run on any machine

This folder is the whole app. Copy it (all of it, including `model/adwoa_lora/` once it's
there) to any Windows machine and it runs the same way it did on the machine it was built on.

## What's in here
```
adwoa_app/
  server.py        the app itself (loads the model, serves the web page and the API)
  install.bat       one-time setup on a new machine
  run.bat           starts Adwoa
  requirements.txt  the Python packages it needs (torch is handled separately by install.bat)
  model/adwoa_lora/ Adwoa's trained adapter — the actual "her" part. NOT in GitHub (too big,
                     and it's trained on real lab/home data) — copy this in by hand.
```

## Installing on a new machine
1. Copy the whole `adwoa_app` folder to the new machine (a USB drive, a zip over the network,
   whatever's easiest) — **including `model/adwoa_lora/`**, which isn't in GitHub.
2. Make sure Python 3.10 or newer is installed (python.org), with "Add to PATH" checked.
3. Double-click `install.bat`. It will:
   - make its own virtual environment inside this folder (`.venv`, so it never clashes with
     anything else installed on that machine)
   - detect whether the machine has an NVIDIA GPU and install the matching build of torch
     (CUDA build if yes, plain CPU build if no — Adwoa works either way, just slower on CPU)
   - install everything else Adwoa needs
4. Double-click `run.bat`. First run downloads the ~3 GB base model from Hugging Face (needs
   internet, one time only, then it's cached); after that it loads from disk each time.

## Using it
`run.bat` opens your browser automatically to Adwoa's page — paste a security event, click
Analyze, see the JSON verdict. The same thing is reachable as an API from any program:

```
POST http://127.0.0.1:<port>/analyze
{"event": "Source: Wazuh\nAgent: ...\n..."}
```

(the exact port is printed when it starts — it tries a short list and picks whichever one the
machine actually allows, since some machines silently block common ports like 8000)

## What "any machine" actually means here
- **Works on:** any Windows machine with Python installed. Best with an NVIDIA GPU (fast);
  works on CPU-only too, just noticeably slower per answer — worth trying before assuming it's
  unusable.
- **Needs internet** the first time (to download packages and the base model), not after.
- **Not yet:** a true one-click installer (a single .exe with no Python needed), a Mac/Linux
  version (the code itself is cross-platform, but `install.bat`/`run.bat` are Windows-specific —
  the equivalent `.sh` scripts would need writing), or packaging small enough to email around (the
  base model alone is ~3 GB, so moving this between machines means a USB drive or a shared
  network folder, not an email attachment).
