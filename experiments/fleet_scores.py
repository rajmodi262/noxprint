"""Score of every test truck, for the dashboard. Same data, model and seeds as fleet_test.py, so the result does not change."""

import numpy as np
import pandas as pd

from fleet_test import DATA, ROOT, features, model, readouts, specs, training

if __name__ == "__main__":
    level, own, spec, y = training()
    d = readouts("test")
    order = d.vehicle_id.drop_duplicates().to_numpy()
    levels, o = features(d, np.full(len(order), np.inf))
    score = np.mean(
        [
            model(k).fit(np.c_[level, own, spec], y).predict_proba(np.c_[levels, o, specs("test", order)])[:, 1]
            for k in range(3)
        ],
        axis=0,
    )
    truth = pd.read_csv(DATA / "test_labels.csv").set_index("vehicle_id").class_label.loc[order].to_numpy()
    t = pd.DataFrame(
        dict(
            truck=order,
            score=score.round(5),
            repair=(truth > 0).astype(int),
            age=levels[:, 0].round(1),
            readings=levels[:, 1].astype(int),
            truck_type=pd.read_csv(DATA / "test_specifications.csv")
            .set_index("vehicle_id")
            .Spec_0.loc[order]
            .to_numpy(),
        )
    )
    t["place"] = t.score.rank(ascending=False, method="first").astype(int)
    top = t.place <= round(len(t) * 0.05)
    assert t.repair[top].sum() == 24, "differs from fleet_sealed.txt"
    t.sort_values("place").to_csv(ROOT / "experiments/fleet_scores.csv", index=False)
    print(
        t.groupby(pd.qcut(t.place, 10, labels=False)).repair.agg(["sum", "mean"]), t.truck_type.value_counts(), sep="\n"
    )
