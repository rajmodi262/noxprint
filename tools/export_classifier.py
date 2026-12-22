"""Generate portable model constants and MATLAB regression cases from the verified Python model."""

import csv
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from noxprint import analyse, batch, features, workflow  # noqa: E402

DEST = ROOT / "matlab"


def nodes(model):
    """One-based absolute child indices. Zero denotes a leaf feature."""
    classifier, columns, limit = model
    assert np.array_equal(classifier.classes_, np.arange(4))
    assert list(classifier.feature_names_in_) == columns
    assert classifier.n_trees_per_iteration_ == 4
    yield [*classifier._baseline_prediction[0], limit, analyse.SURE, 0]
    offset = 1
    for layer in classifier._predictors:
        for cls, tree in enumerate(layer, 1):
            for index, row in enumerate(tree.nodes):
                assert not row["is_categorical"]
                yield [
                    cls if index == 0 else 0,
                    0 if row["is_leaf"] else int(row["feature_idx"]) + 1,
                    row["num_threshold"],
                    row["missing_go_to_left"],
                    int(row["left"]) + offset,
                    int(row["right"]) + offset,
                    row["value"],
                ]
            offset += len(tree.nodes)


def write_model(model, path):
    with path.open("w", newline="", encoding="ascii") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["end_h", *model[1]])
        writer.writerows(nodes(model))


def examples(model):
    _, trip, _ = next(batch.trips(workflow.DEMO / "Engine C.parquet"))
    rows, expected = [], []
    clock = []
    for scenario, (fault, size) in enumerate(zip(features.CLASSES, (0, 10, 30, 0))):
        result = analyse.analyse(trip, model, fault, size, include_features=True)
        inputs = result["inputs"]
        probs = model[0].predict_proba(inputs)
        rows.extend(inputs.to_numpy())
        clock.extend(result["flag_h"])
        expected.extend(np.column_stack((np.full(len(inputs), scenario), probs, result["flagged"])))
    return rows, clock, expected


def main():
    model = analyse.load_model()
    write_model(model, DEST / "classifier.csv")
    rows, clock, expected = examples(model)
    np.savetxt(
        DEST / "test_inputs.csv",
        np.column_stack([clock, rows]),
        delimiter=",",
        fmt="%.17g",
        header="end_h," + ",".join(model[1]),
        comments="",
    )
    np.savetxt(
        DEST / "test_expected.csv",
        expected,
        delimiter=",",
        fmt="%.17g",
        header="scenario,unchanged,loss,drift,stuck,flag",
        comments="",
    )
    print(f"{len(rows)} checks across four Engine C scenarios")


if __name__ == "__main__":
    main()
