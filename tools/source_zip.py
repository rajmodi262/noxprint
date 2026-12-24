"""Build a source-only ZIP from the working copies of indexed public files."""

import argparse
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = {
    ".gitattributes",
    ".gitignore",
    "README.md",
    "LICENSE",
    "requirements.txt",
    "requirements-dev.txt",
    "service",
    "ruff.toml",
    "run_app.py",
    "src",
    "samples",
    "tests",
    "tools",
    "experiments",
    "business",
    "models",
    "matlab",
    "docs",
    "film",
    "powerbi",
}
LOCAL = "powerbi/NOxPrint.SemanticModel/definition/expressions.tmdl"


def pilot_files():
    yield from (
        "docs/PILOT.md",
        "matlab/verify_studio.m",
        "matlab/online_R2026b/NOxPrint_EngineC.png",
        "matlab/online_R2026b/verification.json",
        "matlab/online_R2026b/verification_log.txt",
        "service/logging.json",
        "tools/matlab_pack.py",
        "tools/field_trial.py",
        "tools/queue_recovery.py",
        "tests/test_field_trial.py",
        "tests/test_queue_recovery.py",
        "powerbi/presentation.py",
    )
    for page in ("sql", "workshop", "exhaust", "faults", "injector", "ship_engine", "mtu_engines", "proof"):
        yield f"powerbi/NOxPrint dashboard.Report/definition/pages/{page}/visuals/{page}_context/visual.json"


def manifest(pilot=False):
    index = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = {raw.decode("utf-8") for raw in index.split(b"\0") if raw}
    if pilot:
        files.update(pilot_files())
    for name in sorted(files):
        if name.split("/")[0] not in PUBLIC or name == LOCAL:
            continue
        p = ROOT / name
        if p.is_symlink() or not p.resolve().is_relative_to(ROOT) or not p.is_file():
            raise ValueError(f"Expected a local regular file: {name}")
        if set(p.relative_to(ROOT).parts) & {".git", ".pbi", "private", "__pycache__"}:
            raise ValueError(f"Unexpected local file: {name}")
        yield name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "dist/3.0.2/NOxPrint-3.0.2-Source.zip")
    parser.add_argument("--pilot", action="store_true", help="Include the reviewed pilot companion files.")
    args = parser.parse_args()
    dest = args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    files = list(manifest(args.pilot))
    if not {"powerbi/expressions.template", "powerbi/configure_files.py", "run_app.py"}.issubset(files):
        raise ValueError("Stage the complete release before creating a ZIP.")
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
        for name in files:
            archive.write(ROOT / name, "NOxPrint/" + name)
    with zipfile.ZipFile(dest) as archive:
        if archive.testzip() or len(archive.namelist()) != len(files):
            raise ValueError("Source archive verification failed.")
    print(f"{len(files)} public files saved in {dest}")


if __name__ == "__main__":
    main()
