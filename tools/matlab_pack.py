"""Build a public-fixture-only package. No analyst database, uploads or credentials."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from noxprint import workflow as wf  # noqa: E402

FILES = (
    "nox_diagnose.m",
    "nox_outlook.m",
    "nox_score.m",
    "test_nox_diagnose.m",
    "test_nox_score.m",
    "test_nox_outlook.m",
    "verify_studio.m",
    "classifier.csv",
    "test_expected.csv",
    "test_inputs.csv",
)


def build(dest, check=False):
    dest = Path(dest).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / "NOxPrint_Verify301"
        folder.mkdir()
        for name in FILES:
            shutil.copyfile(ROOT / "matlab" / name, folder / name)
        from unittest.mock import patch

        with patch.dict(os.environ, LOCALAPPDATA=str(root)):
            items, stats = wf.scan(wf.DEMO)
            assert not stats["errors"] and len(items) == 6
            for i, item in enumerate(sorted(items, key=lambda x: x["trip"]), 1):
                wf.export_features(item, folder / f"trip_{i}.csv")
                np.savetxt(
                    folder / f"reference_{i}.csv",
                    np.array(item["chart"], dtype=float),
                    delimiter=",",
                    fmt="%.17g",
                    comments="",
                    header="end_h,score,flag",
                )
        if check:
            programs = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs/GNU Octave"
            octave = shutil.which("octave-cli") or next(programs.glob("*/mingw64/bin/octave-cli*.exe"), None)
            if not octave:
                raise SystemExit("Octave CLI unavailable.")
            subprocess.run(
                [str(octave), "--quiet", "--no-gui", "--eval", "verify_studio(false)"],
                cwd=folder,
                check=True,
                timeout=150,
            )
        archive = root / "bundle.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(folder.iterdir()):
                z.write(f, f.relative_to(root))
        with zipfile.ZipFile(archive) as z:
            assert len(z.namelist()) == 22 and z.testzip() is None
        with dest.open("xb") as stream, archive.open("rb") as source:
            shutil.copyfileobj(source, stream)
        print(dest)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--octave", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "dist/pilot/NOxPrint_Verify301.zip")
    args = parser.parse_args()
    build(args.out, args.octave)
