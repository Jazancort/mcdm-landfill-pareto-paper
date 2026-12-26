# -*- coding: utf-8 -*-
"""r3_amplitudes.py -- TV, N_eff e m_eff da normalizacao vetorial para cada vetor nominal do X2."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r3_core as rc
from r3_run import nominal_vectors, OUTROOT

df = rc.load_df_via()
amp = {}
for j, k in enumerate(rc.COL_NAMES):
    x = df[rc.COL[k]].values.astype(float)
    if k == "aspect":
        x = ((x >= 90) & (x <= 180)).astype(float)
        mm = x
    else:
        mm = rc._norm(x, x)
    amp[k] = 1.0 / max(np.sqrt((mm ** 2).sum()), 1e-12)
A = np.array([amp[k] for k in rc.COL_NAMES])
rows = []
for name, w in nominal_vectors(100):
    weff = w * A
    weff = weff / weff.sum()
    delta = weff - w
    tv = 0.5 * np.abs(delta).sum()
    meff = (np.abs(delta).sum() ** 2) / max((delta ** 2).sum(), 1e-18)
    neff = 1.0 / (w ** 2).sum()
    rows.append(dict(vec=name, TV=tv, m_eff=meff, N_eff_w=neff, w_max=w.max()))
out = OUTROOT / "x2"
out.mkdir(parents=True, exist_ok=True)
pd.DataFrame(rows).to_csv(out / "x2_amplitudes.csv", index=False)
print(pd.DataFrame(rows).describe().round(3).to_string())
