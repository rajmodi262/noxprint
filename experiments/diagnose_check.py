"""Compare every public sample's Workbench export with MATLAB-compatible inference via Octave."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from noxprint import workflow as flow  # noqa: E402


def main():
    programs = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs/GNU Octave"
    octave = shutil.which("octave-cli") or next(programs.glob("*/mingw64/bin/octave-cli-*.exe"), None)
    if not octave:
        raise SystemExit("Install GNU Octave or put octave-cli on PATH.")
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        os.environ["LOCALAPPDATA"] = folder
        items, stats = flow.scan(flow.DEMO)
        assert stats["errors"] == 0 and len(items) == 6
        code = "addpath('" + (ROOT / "matlab").as_posix().replace("'", "''") + "');"
        for i, item in enumerate(items):
            flow.export_features(item, scratch / f"in{i}.csv")
            code += (
                f"r=nox_diagnose('in{i}.csv');dlmwrite('out{i}.csv',[r.end_h,r.score,r.flagged],'precision','%.17g');"
            )
        subprocess.run([octave, "--quiet", "--no-gui", "--eval", code], cwd=scratch, check=True)
        total, worst = 0, 0
        for i, item in enumerate(items):
            result = np.loadtxt(scratch / f"out{i}.csv", delimiter=",")
            expected = np.array(item["chart"])
            np.testing.assert_allclose(result, expected, rtol=0, atol=1e-10)
            worst = max(worst, np.max(np.abs(result[:, 1] - expected[:, 1])))
            total += len(result)
            print(item["trip"], len(result), int(result[:, 2].sum()), "alerts")
        print(f"{total} checks, maximum score difference {worst:.3g}")


if __name__ == "__main__":
    main()
