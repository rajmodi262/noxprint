"""Package an isolated application directory only. Never capture the working tree or local queues."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse

root = Path(__file__).resolve().parents[1]


def main():
    opt = argparse.ArgumentParser()
    opt.add_argument("--dir", type=Path, default=root / "dist/3.0.2/NOxPrint")
    opt.add_argument("--out", type=Path, default=root / "dist/3.0.2/NOxPrint-3.0.2-Windows.zip")
    args = opt.parse_args()
    folder = args.dir.resolve()
    names = {
        "NOxPrint.exe",
        "START-HERE.html",
        "NOxPrint-3.0.mp4",
        "matlab/nox_diagnose.m",
        "_internal/noxprint/atlas/engine.png",
        "docs/STUDIO_3.md",
        "pictures/studio3.png",
        "Engine-B-handoff.html",
        "samples/example.csv",
        "schedule_scan.ps1",
        "licenses/NOTICE.txt",
        "licenses/LGPL-3.0.txt",
        "licenses/GPL-3.0.txt",
    }
    assert all((folder / name).is_file() for name in names)
    gpl_only = [p.name for p in folder.rglob("*") if "Charts" in p.name or "virtualkeyboard" in p.name.lower()]
    assert not gpl_only, gpl_only
    assert len(list((folder / "_internal/noxprint/atlas").glob("*.jpg"))) == 57
    for path in ["models/frozen.json", "models/noxprint.joblib", "samples/example.csv"]:
        assert (folder / "_internal" / path).read_bytes() == (root / path).read_bytes()
    assert not args.out.resolve().is_relative_to(folder)
    with ZipFile(args.out, "x", compression=ZIP_DEFLATED, compresslevel=4) as z:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                sub = path.relative_to(folder)
                if (
                    set(sub.parts) & {"private", ".git", ".pbi", "__pycache__"}
                    or path.suffix == ".sqlite3"
                    or not path.resolve().is_relative_to(folder)
                ):
                    raise ValueError(str(sub))
                z.write(path, "NOxPrint/" + sub.as_posix())
    with ZipFile(args.out) as z:
        assert z.testzip() is None
        print(args.out, len(z.namelist()), args.out.stat().st_size)


if __name__ == "__main__":
    main()
