"""Every stored fault code about the catalyst, the NOx sensors or the AdBlue system, from the info sheets of all EPA workbooks. Writes fault_codes.csv"""

import re
from multiprocessing import Pool
from pathlib import Path
import pandas as pd
from python_calamine import CalamineWorkbook

WORDS = re.compile(r"SCR|NOx|NH3|Urea|Reductant|Diesel Exhaust Fluid|Catalyst|Conversion Efficiency", re.I)


def one(path):
    out = []
    try:
        wb = CalamineWorkbook.from_path(str(path))
        for s in wb.sheet_names:
            if "xml" not in s.lower():
                continue
            rows = wb.get_sheet_by_name(s).to_python()
            m = {}
            for r in rows:
                if len(r) > 1 and str(r[0]).strip() and str(r[1]).strip():
                    m.setdefault(re.sub(r"\s", "", str(r[0])), []).append(str(r[1]).strip())

            def g(k):
                return " | ".join(m.get(k, []))

            out.append(
                dict(
                    file=path.stem,
                    sheet=s,
                    miles=g("VehicleStartOdometerNumber")[:40],
                    code=g("DeviceCodeIdentifier")[:1500],
                    text=g("DeviceCodeDescriptionText")[:3000],
                    action=g("DeviceCodeActionText")[:1500],
                    passed=g("VehiclePassFailIdentifier")[:60],
                    nox_pass_ratio=g("VehiclePassRatioNOXValue")[:60],
                    comment=" | ".join(x for k, v in m.items() if "omment" in k for x in v)[:2500],
                )
            )
    except Exception as e:
        out.append(dict(file=path.stem, sheet="FAILED", text=str(e)[:200]))
    return out


if __name__ == "__main__":
    f = sorted(p for p in Path("data/raw").rglob("*.xlsx") if not p.name.startswith("~$"))
    with Pool(5) as p:
        t = pd.DataFrame([r for q in p.imap_unordered(one, f) for r in q])
    t.sort_values(["file", "sheet"]).to_csv("experiments/fault_codes.csv", index=False)
    print(len(f), "files", len(t), "sheets; failed:", list(t[t.sheet == "FAILED"].file))
    h = t[t.text.fillna("").str.contains(WORDS)]

    def parts(x):
        return " || ".join(q.strip()[:200] for q in re.split(r"[|;\n]|[.] (?=[0-9])", str(x)) if WORDS.search(q))[:900]

    for _, r in h.iterrows():
        print(
            f"## {r.file} / {r.sheet} / {r.miles} miles / {r.passed} / NOx pass ratio {r.nox_pass_ratio}",
            "  " + parts(r.text),
            "  did: " + str(r.action)[:260],
            sep="\n",
        )
