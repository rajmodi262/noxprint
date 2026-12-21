"""Ask the public OSV database for known security problems in the libraries inside the app. It sends only library names and versions.
Give a JSON list of {name, version} as the first argument, for example from `pip list --format=json`. Writes library_check.txt"""

import json
import sys
import urllib.request
from datetime import date

found = json.load(open(sys.argv[1], encoding="utf-8-sig"))
body = {"queries": [{"package": {"name": p["name"], "ecosystem": "PyPI"}, "version": p["version"]} for p in found]}
ask = urllib.request.Request(
    "https://api.osv.dev/v1/querybatch", json.dumps(body).encode(), {"Content-Type": "application/json"}
)
answers = json.load(urllib.request.urlopen(ask, timeout=50))["results"]
lines = [f"{len(found)} libraries of the build environment, asked at osv.dev on {date.today():%d %B %Y}."]
for p, a in zip(found, answers):
    ids = ", ".join(v["id"] for v in a.get("vulns", []))
    lines.append(f"{p['name']:28}{p['version']:14}{ids or 'nothing known'}")
open("experiments/library_check.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
