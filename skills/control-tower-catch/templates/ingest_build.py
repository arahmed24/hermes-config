# Build an ingest payload from `tower.py state`, preserving signal keys and updating text.
# Fixes: use "key" not "signal"; coerce sparkline to list.
import json, subprocess, os
st = json.loads(subprocess.check_output(["/usr/bin/python3", os.path.expanduser("~/.hermes/scripts/tower.py"), "state"]))
signals = []
for s in st["inbox"]:
    sp = s.get("sparkline") or []
    if isinstance(sp, str):
        try: sp = json.loads(sp)
        except Exception: sp = []
    signals.append({"key": s["signal"], "domain": s["domain"], "verdict": s.get("verdict","watch"),
                    "title": s.get("title", s["signal"]), "value": s.get("value",""),
                    "note": s.get("note",""), "evidence": s.get("evidence",""), "sparkline": sp})
domains = [{"name": d["name"], "lamp": d["lamp"], "note": d.get("note","")} for d in st["domains"]]
path = os.path.expanduser("~/.hermes/cache/scratch/tower_ingest.json")
json.dump({"domains": domains, "signals": signals}, open(path,"w"), indent=1)
print("wrote", path, len(signals))
