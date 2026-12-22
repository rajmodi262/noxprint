"""Point both Power BI projects at this checkout's CSV exports. No database is needed."""

from pathlib import Path
import os
import tempfile

HERE = Path(__file__).resolve().parent


def configure(root=HERE):
    data = (root / "data").resolve()
    cfg = root / "NOxPrint.SemanticModel/definition/expressions.tmdl"
    text = (root / "expressions.template").read_text(encoding="utf-8")
    if 'expression Folder = ""' not in text or not (data / "engines.csv").is_file():
        raise ValueError("Missing configuration template or report data.")
    folder = (str(data) + os.sep).replace('"', '""')
    text = text.replace('expression Folder = ""', f'expression Folder = "{folder}"')
    with tempfile.NamedTemporaryFile(dir=cfg.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, cfg)
    finally:
        tmp.unlink(missing_ok=True)
    return cfg


if __name__ == "__main__":
    print(f"Updated {configure()}. Open either PBIP report and refresh.")
