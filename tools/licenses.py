"""Collect the licence texts of everything the Windows build ships. Run with the build environment's Python."""

from importlib.metadata import distribution
from pathlib import Path
import shutil
import sys

SHIPPED = (
    "numpy pandas scipy scikit-learn joblib threadpoolctl pyarrow python-calamine python-dateutil pytz tzdata "
    "XlsxWriter pyinstaller"
).split()


def main(out):
    out.mkdir(parents=True)
    for path in (Path(__file__).parent / "licenses").glob("*.txt"):
        shutil.copy(path, out)
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", out / "Python.txt")
    for name in SHIPPED:
        files = [
            f
            for f in distribution(name).files
            if f.parts[0].endswith(".dist-info") and any(k in f.name.upper() for k in ("LICEN", "COPYING", "NOTICE"))
        ]
        if not files:
            raise SystemExit(f"No licence text found for {name}")
        text = "\n\n".join(f"{f.name}\n\n{f.locate().read_text(encoding='utf-8')}" for f in files)
        (out / f"{name}.txt").write_text(f"{name} {distribution(name).version}\n\n{text}", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
