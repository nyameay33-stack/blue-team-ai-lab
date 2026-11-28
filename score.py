# Use the trained model on a NEW export without retraining.
# Usage: py score.py path\to\new_export.csv
import sys, joblib
from features import CATEGORIES, load_export, to_windows

saved = joblib.load("model/my_ai.joblib")
win = to_windows(load_export(sys.argv[1]))
win["score"] = saved["model"].decision_function(win[CATEGORIES])
win["unusual"] = saved["model"].predict(win[CATEGORIES]) == -1
flag = win[win["unusual"]].sort_values("score")
print(f"{len(flag)} unusual windows out of {len(win)} (most unusual first):\n")
for (agent, w), row in flag.iterrows():
    c = row[CATEGORIES]
    print(f"{w:%Y-%m-%d %H:%M}  {agent:<18} {int(c.sum()):>4} alerts, mostly {c.idxmax()} ({int(c.max())})")
