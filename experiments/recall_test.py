"""The real-fault test from docs/RECALL_TEST_RULE.md. Steps: limit (before the download), load, test."""
import glob, json, re, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "src")
from noxprint import analyse as A, coldkey as K, loader as L
from noxprint.method import OFFSET
from python_calamine import CalamineWorkbook
RAW, CACHE, LOW, HIGH = Path("data/raw/recall"), Path("data/cache/recall"), 250, 300
RECALLED = ["ACEXH0408BAH", "ACEXH0408BAL", "ACEXH0540LAR", "BCEXH0505CAC", "BCEXH0540LAQ", "BCEXH0912XAQ", "BCEXH0729XAC"]
NAME = re.compile(r"^(\d{4})-(.+?)(?:-?TEST-DATA.*)?$")

def family(stem):
    """2012-BCEXH0540-LAQ-TEST-DATA -> BCEXH0540LAQ. One EPA file name lacks the H of its family."""
    f = NAME.match(stem.upper()).group(2).replace("-", "").replace(".", ""); return "ACEXH0408BAH" if f == "ACEX0408BAH" else f

def level(path):
    d = pd.read_parquet(path); return K.ratio_between(d, LOW, HIGH)

def limit():
    f = [p for p in glob.glob("data/cache/2016/*.parquet") + glob.glob("data/cache/2018/*.parquet") + glob.glob("data/cache/sealed/*.parquet") if not re.search("DCEXH0408BAP|0729XBA", p)]
    with Pool(8) as p: v = p.map(level, f)
    t = pd.DataFrame({"engine": [re.sub(r"-\d$", "", Path(x).stem.split("__")[0]) for x in f], "level": v}).dropna().groupby("engine")["level"].median()
    out = {"engines": len(t), "median": round(t.median(), 4), "limit_95": round(float(t.quantile(.95)), 4), "unit": "g NOx per kg CO2 at 250-300 C"}
    json.dump(out, open("experiments/peer_limit.json", "w"), indent=1); print(out)

def old_layout(rows, where="sheet", parse=L.parse_data_sheet):
    """Some 2011 sheets have NOx mass without the humidity correction, and no cold or test-zone flag. Add the missing columns, the flags empty."""
    top = [[str(c).strip().lower() for c in r] for r in rows[:6]]; h = next((i for i, r in enumerate(top) if "local_time" in r), None)
    if h is None or "nox_mass_sec_final" in top[h]: return parse(rows, where)
    u = next(i for i, r in enumerate(top) if "g/s" in r); j = top[h].index("nox_mass_sec"); width = len(top[h])
    add = lambda i, r: [*r, *[""] * (width - len(r)), *((r[j], "", "") if i > max(h, u) else ("nox_mass_sec_final", "aftertreament_cold_ops_flag", "ntez_flag") if i == h else ("g/s", "", "") if i == u else ("", "", ""))]
    return parse([add(i, r) for i, r in enumerate(rows)], where)
L.parse_data_sheet = old_layout

def load_one(path):
    """One workbook -> Parquet files, mileage and engine facts per test."""
    path, rows = Path(path), []; fam, year = family(path.stem), path.stem[:4]
    try:
        wb = CalamineWorkbook.from_path(str(path)); facts = {}
        for s in wb.sheet_names:
            if "xml" in s.lower():
                m = {re.sub(r"\s", "", str(r[0])): r[1] for r in wb.get_sheet_by_name(s).to_python() if len(r) > 1 and r[0]}
                facts[re.sub(r"xml|[\s_-]|test", "", s.lower())] = m
        sheets = [x[:3] for x in L.read_workbook(path)]; names = [x[0] for x in sheets]; kept = []   # one EPA workbook repeats four trucks under a fifth name
        for x in sorted(sheets, key=lambda x: names.count(x[0])):                        # a repeated recording keeps the name that has the fewest sheets
            if not any(x[2].equals(k[2]) for k in kept): kept.append(x)
        for test, truck, d in kept:
            if d.cold.isna().all(): d["cold"] = (d.exhaust_c < 250).astype(float)            # 2011 layout: no flag, so use the 250 C limit behind it
            short = test.split("_", 1)[1]; m = next((v for k, v in facts.items() if re.sub(r"[\s_-]", "", short.lower()) in k), {})
            engine = f"{fam}_{truck.split('_', 1)[1]}"; out = CACHE / f"{year}_{fam}__{short}.parquet"; d.to_parquet(out, index=False)
            num = lambda k: pd.to_numeric(str(m.get(k, "")).replace(",", ""), errors="coerce")
            rows.append(dict(year=year, family=fam, engine=f"{year}_{engine}", test=short, file=out.name, rows=len(d), miles=num("VehicleStartOdometerNumber"), codes=str(m.get("DeviceCodeDescriptionText", ""))[:300], action=str(m.get("DeviceCodeActionText", ""))[:200]))
    except Exception as e: rows.append(dict(year=year, family=fam, engine="", test="FAILED", file=path.name, rows=0, miles=np.nan, codes=f"{type(e).__name__}: {e}"[:250], action=""))
    return rows

def load():
    with Pool(5) as p: t = pd.DataFrame([r for x in p.imap_unordered(load_one, sorted(RAW.glob("*.xlsx"), key=lambda q: -q.stat().st_size)) for r in x])
    t = t.sort_values(["year", "family", "test"]); t.to_csv("experiments/recall_tests.csv", index=False)
    print(t.groupby(["year", "family"]).agg(tests=("test", "size"), rows=("rows", "sum"), miles=("miles", "median")).to_string()); print(t[t.test == "FAILED"][["file", "codes"]].to_string())

def model_result(path):
    r = A.analyse(pd.read_parquet(path), MODEL); return r["status"], r.get("kind", ""), r.get("share", 0.0)
def start(): global MODEL; MODEL = A.load_model()

def auc(a, b): return float(np.mean([(x > b).mean() + .5 * (x == b).mean() for x in a]))

def test():
    t = pd.read_csv("experiments/recall_tests.csv"); t = t[t.test != "FAILED"].copy(); files = [CACHE / f for f in t.file]
    with Pool(8, start) as p: t["level"] = p.map(level, files); m = p.map(model_result, files)
    t["status"], t["pattern"], t["share"] = zip(*m); t["recalled"] = t.family.isin(RECALLED)
    t.to_csv("experiments/recall_result.csv", index=False)
    e = t.groupby("engine").agg(family=("family", "first"), recalled=("recalled", "first"), level=("level", "median"), miles=("miles", "median")).dropna(subset=["level"])
    lim = json.load(open("experiments/peer_limit.json"))["limit_95"]; R, C = e[e.recalled], e[~e.recalled]; rng = np.random.default_rng(0)
    say = [f"{len(t)} trips. Engines with a value at 250-300 C: {len(R)} recalled in {R.family.nunique()} families, {len(C)} comparison in {C.family.nunique()} families"]
    g = [{f: x.level.to_numpy() for f, x in q.groupby("family")} for q in (R, C)]; draw = lambda d: np.concatenate([d[k] for k in rng.choice(list(d), len(d))])
    b = np.percentile([auc(draw(g[0]), draw(g[1])) for _ in range(3000)], [2.5, 97.5]); a = auc(R.level, C.level)
    say += [f"1 Separation: {100*a:.0f}% of pairs, 95% range {100*b[0]:.0f} to {100*b[1]:.0f}  -> {'PASS' if a >= .7 and b[0] > .5 else 'FAIL'}", f"  middle value: recalled {R.level.median():.2f}, comparison {C.level.median():.2f} g/kg"]
    r, c = (R.level > lim).mean(), (C.level > lim).mean(); say += [f"2 Peer limit {lim}: recalled {100*r:.0f}% ({(R.level > lim).sum()} of {len(R)}), comparison {100*c:.0f}% ({(C.level > lim).sum()} of {len(C)})  -> {'PASS' if r >= .25 and r >= 2 * c else 'FAIL'}"]
    def wear(q):
        q = q.dropna(subset=["miles"]); q = q[q.miles > 0].copy(); y = np.log(q.level + OFFSET); x = np.log(q.miles)
        return (x - x.groupby(q.family).transform("mean")).to_numpy(), (y - y.groupby(q.family).transform("mean")).to_numpy()
    for name, q in (("recalled", R), ("comparison", C)):
        x, y = wear(q); rho = lambda i: pd.Series(x[i]).corr(pd.Series(y[i]), "spearman"); n = len(x); z = np.nanpercentile([rho(rng.integers(0, n, n)) for _ in range(3000)], [2.5, 97.5]); v = rho(np.arange(n))
        say += [f"3 Wear, {name}: rank correlation of NOx with mileage inside families {v:.2f}, 95% range {z[0]:.2f} to {z[1]:.2f} ({n} engines)" + (f"  -> {'PASS' if z[0] > 0 else 'FAIL'}" if name == "recalled" else "")]
    for name, q in (("recalled", t[t.recalled]), ("comparison", t[~t.recalled])):
        j = q[q.status != "short"]; say += [f"Frozen within-trip model, {name}: {(j.status == 'pattern').sum()} of {len(j)} judged trips with an alarm, {len(q) - len(j)} not judged"]
    f = e.groupby(["recalled", "family"]).agg(engines=("level", "size"), middle=("level", "median"), highest=("level", "max"), over_limit=("level", lambda v: int((v > lim).sum())), miles=("miles", "median")).round(2)
    text = "\n".join(say) + "\n\n" + f.to_string(); open("experiments/recall_result.txt", "w").write(text); print(text)

if __name__ == "__main__": {"limit": limit, "load": load, "test": test}[sys.argv[1]]()
