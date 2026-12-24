#%% imports
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython import get_ipython
from pathlib import Path

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

#%% import data

DATA_ROOT = Path(__file__).resolve().parent / "droplet_data"

df0 = pd.read_csv(DATA_ROOT / "img_D0_cellpose.csv")
df1 = pd.read_csv(DATA_ROOT / "img_D1_cellpose.csv")
df2 = pd.read_csv(DATA_ROOT / "img_D2_2_cellpose.csv")
df3 = pd.read_csv(DATA_ROOT / "img_D3_2_cellpose.csv")

d_mu = {"D0": df0["d"].mean(), "D1": df1["d"].mean(), "D2": df2["d"].mean(), "D3": df3["d"].mean()}
d_std = {"D0": df0["d"].std(), "D1": df1["d"].std(), "D2": df2["d"].std(), "D3": df3["d"].std()}
l_mu = np.asarray([d_mu[k] for k in d_mu.keys()])

for k, m, s in zip(d_mu.keys(), d_mu.values(), d_std.values()):
    print(f"{k}: {m:.2f}px ± {s:.2f}px")

#%% analyze data

parameter_level_matrix = [[0, 0, 0],
                          [0, 1, 1],
                          [1, 0, 1],
                          [1, 1, 0]]

parameter_level_matrix = np.array(parameter_level_matrix)

param_names = ["pcr", "N_o", "pdr"]

results = {}
for i, p in enumerate(param_names):
    col = parameter_level_matrix[:, i]
    lo = np.mean(l_mu[col == 0])
    hi = np.mean(l_mu[col == 1])
    results[p] = {
        "lo": lo,
        "hi": hi,
        "delta": hi - lo,
        "abs_delta": abs(hi - lo),
    }

for p, r in sorted(results.items(), key=lambda x: x[1]["abs_delta"], reverse=True):
    print(f"{p:>4s} | lo={r['lo']:.2f}  hi={r['hi']:.2f}  delta={r['delta']:+.2f}")

#%% Check flow rate dependance

md_tot = np.array([250, 110, 360, 310]) # [g/s]

results = {}
for i, p in enumerate(param_names):
    col = parameter_level_matrix[:, i]
    lo = np.mean(md_tot[col == 0])
    hi = np.mean(md_tot[col == 1])
    results[p] = {
        "lo": lo,
        "hi": hi,
        "delta": hi - lo,
        "abs_delta": abs(hi - lo),
    }

for p, r in sorted(results.items(), key=lambda x: x[1]["abs_delta"], reverse=True):
    print(f"{p:>4s} | lo={r['lo']:.2f}  hi={r['hi']:.2f}  delta={r['delta']:+.2f}")
