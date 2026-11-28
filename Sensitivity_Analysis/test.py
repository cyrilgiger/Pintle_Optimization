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

case_path = Path("cases") / "case_0003"

df = pd.read_parquet(case_path / "results" / "spray_summary.parquet")

#%% plotting

key = 'SMD_lag'

plt.figure()
plt.title(key)
plt.plot(df['t'], (df[key]))
# plt.plot(df['t'], (df['SMD_vof']))
plt.minorticks_on()
plt.grid(which='major', color='#dbdada', linestyle='-', lw=0.7)
plt.grid(which='minor', color='#dbdada', linestyle=':', lw=0.5)
