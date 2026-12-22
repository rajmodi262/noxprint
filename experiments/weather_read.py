"""Outside temperature, height and humidity of each road test, read once from the EPA workbooks. Writes weather.csv"""

import glob
import os
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook


def read(path):
    try:
        rows, wb = [], CalamineWorkbook.from_path(path)
    except Exception as e:  # damaged workbooks were skipped by the loader, too
        return print("skipped", os.path.basename(path), e) or []
    for n in (n for n in wb.sheet_names if re.search(r"1\s*hz", n, re.I)):
        sheet = wb.get_sheet_by_name(n).to_python()
        head = next((r for r in sheet[:6] if "local_time" in [str(c).strip().lower() for c in r]), None)
        if head is None:
            continue
        at = {str(c).strip().lower(): i for i, c in enumerate(head)}

        def get(c):
            return (
                pd.to_numeric(pd.Series([r[at[c]] for r in sheet[6:]]), errors="coerce")
                if c in at
                else pd.Series([np.nan])
            )

        t, p, h = get("temp_amb"), get("press_amb"), get("humidity_amb")
        p = p[(p > 15) & (p < 32)] * 33.8639  # inches of mercury to millibar
        height = 44330 * (1 - (p / 1013.25) ** 0.1903)  # standard atmosphere, so the weather adds some error
        info = next(
            (
                x
                for x in wb.sheet_names
                if "xml" in x.lower()
                and re.sub(r"1\s*hz|xml|\s", "", x, flags=re.I).lower()
                == re.sub(r"1\s*hz|xml|\s", "", n, flags=re.I).lower()
            ),
            None,
        )
        date = ""
        for r in wb.get_sheet_by_name(info).to_python() if info else []:
            cells = [str(c).strip() for c in r]
            for name in ("TestDate", "TestSelectionDate"):  # the first is better, where it is given
                if name in cells[:-1] and not (date and name == "TestSelectionDate"):
                    date = cells[cells.index(name) + 1][:10]
        short = re.split(r"[\s-]*1\s*hz", n, flags=re.I)[0].split("Test")[-1].strip()
        smooth = height.rolling(300, min_periods=1).median()
        rows.append((os.path.basename(path), f"{os.path.basename(path)[:-5].upper().removesuffix('-TEST-DATA')}_{short}",
                     (t.median() - 32) / 1.8, h.median() * 0.142857, height.median(), smooth.quantile(0.99) - smooth.quantile(0.01),
                     date))  # fmt: skip
    return rows


if __name__ == "__main__":
    files = sorted(glob.glob("data/raw/*/*.xlsx"), key=os.path.getsize, reverse=True)
    with ProcessPoolExecutor(8) as pool:
        rows = sum(pool.map(read, files), [])
    d = pd.DataFrame(rows, columns=["file", "test", "outside_c", "water_g_per_kg", "height_m", "climb_m", "date"])
    d.round(1).to_csv("experiments/weather.csv", index=False)
    print(len(d), d.describe().round(1).to_string(), d.head(3).to_string())
