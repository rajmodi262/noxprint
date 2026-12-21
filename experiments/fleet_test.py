"""Real repairs on a truck fleet (Scania Component X). Rules: docs/MORE_ENGINES_RULE.md

python experiments/fleet_test.py          trained on the training trucks, checked on the validation trucks
python experiments/fleet_test.py sealed   the closed test labels, opened once
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data/scania"
SOON = 48                                                       # "repair soon": within 48 time steps


def readouts(part):
    d = pd.read_csv(DATA / f"{part}_operational_readouts.csv")
    return d.sort_values(["vehicle_id", "time_step"]).reset_index(drop=True)


def features(d, ends):
    """One row per truck, using nothing after its end point. `level`: what the truck is like. `own`: against its own past."""
    names = d.columns[2:]
    x, who, when = d[names].to_numpy("float64"), d.vehicle_id.to_numpy(), d.time_step.to_numpy()
    first = np.flatnonzero(np.r_[True, who[1:] != who[:-1]])
    last = np.r_[first[1:], len(who)]
    level, own = [], []
    for s, e, end in zip(first, last, ends):
        e = s + np.searchsorted(when[s:e], end, side="right")
        now, t = x[e - 1], when[e - 1]
        cut = s + np.searchsorted(when[s:e], t * .75)           # the last quarter of its life so far against the time before
        cut = min(max(cut, s + 1), e - 1) if e - s > 2 else s
        before = x[cut] / max(when[cut], .2)
        lately = (now - x[cut]) / max(t - when[cut], .2)
        level.append(np.r_[t, e - s, now / max(t, .2)])
        own.append(np.log((np.abs(lately) + 1e-3) / (np.abs(before) + 1e-3)))
    return np.array(level), np.array(own)


def specs(part, order):
    s = pd.read_csv(DATA / f"{part}_specifications.csv").set_index("vehicle_id").loc[order]
    return s.apply(lambda c: c.str.extract(r"(\d+)")[0].astype(float)).to_numpy()


def training():
    """Every training truck is cut at random points, as the test trucks are."""
    d, tte = readouts("train"), pd.read_csv(DATA / "train_tte.csv").set_index("vehicle_id")
    order = d.vehicle_id.drop_duplicates().to_numpy()
    life, broke = tte.length_of_study_time_step.loc[order].to_numpy(), tte.in_study_repair.loc[order].to_numpy()
    start = d.groupby("vehicle_id").time_step.first().loc[order].to_numpy()
    rng, parts = np.random.default_rng(0), []
    s = specs("train", order)
    for _ in range(4):
        end = start + rng.random(len(order)) * np.maximum(life - start, 0)
        left = life - end
        known = (broke == 1) | (left > SOON)                    # a study that stops too early says nothing about "soon"
        level, own = features(d, end)
        parts.append((level[known], own[known], s[known], ((broke == 1) & (left <= SOON))[known]))
    return [np.concatenate(p) for p in zip(*parts)]


def model(seed):
    return HistGradientBoostingClassifier(max_iter=250, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=80,
                                          l2_regularization=10, random_state=seed)


def main(sealed):
    level, own, spec, y = training()
    part = "test" if sealed else "validation"
    d = readouts(part)
    order = d.vehicle_id.drop_duplicates().to_numpy()
    truth = pd.read_csv(DATA / f"{part}_labels.csv").set_index("vehicle_id").class_label.loc[order].to_numpy() > 0
    l, o = features(d, np.full(len(order), np.inf))
    s = specs(part, order)
    score = {}
    for name, a, b in (("level only", np.c_[level, spec], np.c_[l, s]), ("level and own past", np.c_[level, own, spec], np.c_[l, o, s])):
        score[name] = np.mean([model(k).fit(a, y).predict_proba(b)[:, 1] for k in range(3)], axis=0)
    score["age only"] = l[:, 0]
    auc = {k: roc_auc_score(truth, v) for k, v in score.items()}
    full, rng, diff, own_auc = score["level and own past"], np.random.default_rng(0), [], []
    for _ in range(2000):
        i = rng.integers(0, len(truth), len(truth))
        a = roc_auc_score(truth[i], full[i])
        own_auc.append(a)
        diff.append(a - roc_auc_score(truth[i], score["level only"][i]))
    low, high = np.percentile(diff, [2.5, 97.5])
    rank = np.argsort(-full)
    mark = (lambda ok: "PASS" if ok else "FAIL") if sealed else (lambda ok: "(development)")
    top = rank[:round(len(truth) * .05)]
    lift = truth[top].mean() / truth.mean()
    lines = [f"{len(truth)} {part} trucks, {truth.sum()} repairs within {SOON} time steps ({truth.mean():.1%})",
             "ROC AUC: " + ", ".join(f"{k} {v:.3f}" for k, v in auc.items()),
             f"C1 AUC {auc['level and own past']:.3f} (95% range {np.percentile(own_auc, 2.5):.3f} to {np.percentile(own_auc, 97.5):.3f})  {mark(auc['level and own past'] >= .65)}",
             f"C2 repairs among the top 5%: {lift:.1f} times the fleet average  {mark(lift >= 2)}",
             f"C3 own past adds {diff and np.mean(diff):+.3f} AUC (95% range {low:+.3f} to {high:+.3f})  {mark(low > 0)}", "",
             "Trucks checked   repairs found   checks with no repair, for each one found"]
    rows = []
    for share in (.02, .05, .1, .2, .3):
        pick = rank[:round(len(truth) * share)]
        hit = truth[pick].sum()
        rows.append(dict(checked=share, found=hit / truth.sum(), empty=(len(pick) - hit) / max(hit, 1)))
        lines.append(f"{share:13.0%}   {hit / truth.sum():13.0%}   {(len(pick) - hit) / max(hit, 1):10.0f}")
    text = "\n".join(lines)
    (ROOT / f"experiments/fleet_{'sealed' if sealed else 'development'}.txt").write_text(text, encoding="utf8")
    if sealed:
        pd.DataFrame(rows).to_csv(ROOT / "experiments/fleet_result.csv", index=False)
    print(text)


if __name__ == "__main__":
    main("sealed" in sys.argv)
