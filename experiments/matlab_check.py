"""Run matlab/nox_score.m and nox_outlook.m in GNU Octave on real trucks and compare every number with Python."""

import glob
import os
import subprocess
import sys
import tempfile
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint import method as M, coldkey as K
from noxprint.outlook import outlook

octave = sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Programs\GNU Octave\*\mingw64\bin\octave-cli-*.exe")))[-1]
files = [f for y in (2016, 2018, "sealed") for f in sorted(glob.glob(f"data/cache/{y}/*.parquet"))[::8]]
with tempfile.TemporaryDirectory() as T:
    T = T.replace("\\", "/")
    for i, f in enumerate(files):
        d = pd.read_parquet(f)
        bad = ((d.zero_check == 1) | (d.regen == 1)).astype(float)
        np.savetxt(
            f"{T}/in{i}.txt", np.column_stack([d.nox_gs, d.co2_gs, d.exhaust_c, d.cold.fillna(0), bad]), fmt="%.17g"
        )
    code = f"addpath('matlab'); for i=0:{len(files) - 1}; x=load(sprintf('{T}/in%d.txt',i)); [s,r,e,c]=nox_score(x(:,1),x(:,2),x(:,3),x(:,4),x(:,5)); h=floor(numel(r)/2); [o1,o2,o3]=nox_outlook(r(1:h),r(h+6:end)); f=fopen(sprintf('{T}/out%d.txt',i),'w'); fprintf(f,'%.17g\\n',[e;c;numel(r);r;s;o1;o2;o3]); fclose(f); end"
    subprocess.run([octave, "--no-gui", "--quiet", "--eval", code], check=True)
    worst = n = 0
    for i, f in enumerate(files):
        o = np.loadtxt(f"{T}/out{i}.txt", ndmin=1)
        d = pd.read_parquet(f)
        r = M.windows(d, M.usable(d)).ratio.to_numpy()
        a, b = M.halves(r)
        s = M.own_score(a, b) if len(b) >= M.PERSIST else np.array([])
        ref, own = K.reference(d)
        want = np.r_[K.efficiency(d), ref if own else np.nan, len(r), r, s, outlook(a, b) or [np.nan] * 3]
        assert len(o) == len(want), (f, len(o), len(want))
        assert (np.isnan(o) == np.isnan(want)).all(), f
        worst = max(worst, np.nanmax(abs(o - want)))
        n += len(o)
print(f"{len(files)} trips, {n} numbers compared, largest difference {worst:.1e}")
assert worst < 1e-6
