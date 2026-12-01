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

case_path = Path().cwd() / "Data" / "case_0020"

df = pd.read_parquet(case_path / "results" / "spray_timeseries.parquet")

#%% plotting

key = 'angle'

plt.figure()
plt.title(key)
plt.plot(df['t'], np.degrees(df[key]))
# plt.plot(df['t'], (df['SMD_vof']))
plt.minorticks_on()
plt.grid(which='major', color='#dbdada', linestyle='-', lw=0.7)
plt.grid(which='minor', color='#dbdada', linestyle=':', lw=0.5)
