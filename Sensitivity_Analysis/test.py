#%% imports
import numpy as np
import pandas as pd
from pathlib import Path
import matplotlib.pyplot as plt
from IPython import get_ipython

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

pi = np.pi

#%% read file

case_path = Path().cwd() / "Data2" / "case_0011"

df = pd.read_parquet(case_path / "results" / "spray_timeseries.parquet")

#%% plotting

key = 'SMD'

plt.figure()
plt.title(key)
plt.plot(df['t'], np.degrees(df[key]))
# plt.plot(df['t'], (df['SMD_vof']))
plt.minorticks_on()
plt.grid(which='major', color='#dbdada', linestyle='-', lw=0.7)
plt.grid(which='minor', color='#dbdada', linestyle=':', lw=0.5)

#%%

with np.load(case_path / "results" / "spray_azimuthal.npz") as data:
    w = data["bin_widths"]
    edges = np.concatenate(([0.0], np.cumsum(w)))
    th_cs = 0.5 * (edges[:-1] + edges[1:])

    plt.figure()
    plt.bar(x=th_cs, height=100 * data["final_v_rel"], width=w, align="center", edgecolor="black", color="skyblue", zorder=2)
    plt.title(r"Final Cumulative Volume vs. $\Theta$")
    plt.xlabel(r"$\Theta$ (rad)", fontsize=11)
    plt.ylabel("Final Cumulative Volume (%)", fontsize=11)
    plt.minorticks_on()
    plt.grid(which="major", color="#dbdada", linestyle="-", alpha=0.7)
    plt.grid(which="minor", color="#dbdada", linestyle=":", alpha=0.5)
    plt.tight_layout()
    plt.show()


