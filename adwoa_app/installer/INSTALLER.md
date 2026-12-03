# Building AdwoaSetup.exe (one-time, ~5 minutes)

1. Download **Inno Setup** (free): https://jrsoftware.org/isdl.php — install it like any normal program.
2. Open `AdwoaSetup.iss` (this folder) in Inno Setup — double-clicking it after install should open it directly.
3. Press **F9** (or Build → Compile).
4. `AdwoaSetup.exe` appears in `installer\Output\`.

That `.exe` is now a real installer. Copy *just that one file* to any Windows machine, run it:
- No admin rights needed — installs to your own user folder
- Creates a **Desktop icon called "Adwoa"**
- Offers to run the one-time setup (`install.bat`) right after — click yes the first time on a new machine

After that, double-clicking the **Adwoa** desktop icon starts her, same as `run.bat` always did — this just wraps it in a proper installer so it's not "copy a folder and find the right script," it's "run this file."

Re-compile anytime the code in `adwoa_app` changes (new model round, code fix) to get an updated installer with the latest version of Adwoa baked in.
