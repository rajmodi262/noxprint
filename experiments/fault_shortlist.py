"""Second marine diesel: give a shortlist instead of one forced name. Made AFTER the result was seen: not a new test.

The signs of each fault are learned at three engine loads, then the faults at the fourth load are named.
This answers a different question from the locked test: "can a fault be named once it has been seen at other loads?"
Run: python experiments/fault_shortlist.py
"""

import numpy as np
import pandas as pd

from unseen_engine_test import FAULTS, LOADS, ROOT, limits, read, signs

LONGEST = 3  # a longer list is no help in a workshop, so the answer is then "cannot tell"


def moves():
    """How far each sign moved from the normal run, on a log scale so that one large move does not hide the rest."""
    limit, out = limits(), {}
    for load in LOADS:
        base = signs(*read(load, "d11"))
        for fault in FAULTS:
            x = (signs(*read(load, fault)) - base) / limit
            out[load, fault] = np.sign(x) * np.log1p(np.abs(x))
    return out


def extra_distance(data, load, fault, learn):
    """For each fault: how much further away it is than the nearest one. 0 is the best fit."""
    d = {k: np.linalg.norm(data[load, fault] - np.mean([data[m, k] for m in learn], axis=0)) for k in FAULTS}
    return pd.Series(d) - min(d.values())


def shortlist(data, load, fault):
    """Every fault that fits about as well as the best one. The margin comes from the three learned loads only."""
    learn = [m for m in LOADS if m != load]
    missed_by = [extra_distance(data, m, k, [o for o in learn if o != m])[k] for m in learn for k in FAULTS]
    extra = extra_distance(data, load, fault, learn).sort_values()
    return list(extra[extra <= np.quantile(missed_by, 0.9)].index)


def main():
    data, rows = moves(), []
    for load, fault in data:
        names = shortlist(data, load, fault)
        rows.append(
            {
                "fault": FAULTS[fault][0],
                "load": load,
                "first_right": names[0] == fault,
                "in_list": fault in names,
                "length": len(names),
                "answer": " or ".join(FAULTS[k][0].lower() for k in names) if len(names) <= LONGEST else "cannot tell",
            }
        )
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / "experiments/fault_shortlist.csv", index=False)
    told = t[t.length <= LONGEST]
    alike = [k for k in FAULTS if FAULTS[k][0] in set(t[t.length > LONGEST].fault)]
    text = "\n".join(
        [
            "Second marine diesel, shortlist. Made after the result was seen. Not a new test.",
            "",
            t.to_string(index=False),
            "",
            f"First name right            {t.first_right.sum()}/{len(t)}   (locked test: 11/40)",
            f"Answer given                {len(told)}/{len(t)}, right fault in the list {told.in_list.sum()}/{len(told)},"
            f" list length {told.length.mean():.1f}",
            f'"Cannot tell"               {len(t) - len(told)}/{len(t)}',
            "Faults that are too alike:  " + ", ".join(FAULTS[k][0].lower() for k in alike),
        ]
    )
    (ROOT / "experiments/fault_shortlist.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
