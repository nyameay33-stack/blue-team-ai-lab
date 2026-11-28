# Shared code: turns Wazuh alerts into the numbers the model learns from.
import pandas as pd

CATEGORIES = ["auth_failure", "auth_success", "session", "privilege_use", "account_change",
              "package_change", "config_assessment", "system_event", "other"]
WINDOW = "10min"

def categorize(rule_id, desc):
    d = str(desc).lower()
    rid = int(rule_id)
    if d.startswith("cis ") or 19000 <= rid < 19100:
        return "config_assessment"          # Wazuh SCA: CIS benchmark checks
    if 2900 <= rid <= 2999 or "dpkg" in d:
        return "package_change"
    if rid in (5901, 5902) or "user added" in d or "group added" in d:
        return "account_change"             # new users and groups: always worth a look
    if rid in (5503, 5557, 2501, 5301) or "missed the password" in d or (
            "fail" in d and ("login" in d or "authentication" in d or "password" in d)):
        return "auth_failure"
    if rid == 5715 or "authentication success" in d:
        return "auth_success"
    if rid in (5501, 5502):
        return "session"
    if rid == 5402 or "sudo" in d:
        return "privilege_use"
    if rid in (501, 502, 503, 504, 506, 5553) or "wazuh agent" in d or "started" in d \
            or "systemd" in d or "misconfiguration" in d:
        return "system_event"
    return "other"

def load_export(path):
    """Read a Wazuh dashboard export (Threat Hunting > Events > Export) and label every alert."""
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df["@timestamp"].astype(str).str.replace(" @ ", " "), errors="coerce")
    df = df.dropna(subset=["time"]).sort_values("time").reset_index(drop=True)
    df["category"] = [categorize(r, d) for r, d in zip(df["rule.id"], df["rule.description"])]
    return df

def to_windows(df):
    """One row per agent per 10 minutes; each column counts alerts of one category."""
    df = df.assign(window=df["time"].dt.floor(WINDOW))
    return (df.groupby(["agent.name", "window", "category"]).size()
              .unstack("category", fill_value=0).reindex(columns=CATEGORIES, fill_value=0))
