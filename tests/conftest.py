import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", str(pathlib.Path(os.environ["WINDIR"]) / "Fonts"))
