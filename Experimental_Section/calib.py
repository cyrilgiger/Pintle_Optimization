#%% imports
import numpy as np
import pandas as pd
from pathlib import Path
import matplotlib.pyplot as plt

from IPython import get_ipython

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

#%% data import 

data_root = Path.cwd() / "calib_data"

df_list = []
for data_file in data_root.glob("*.csv"):
    df_file = pd.read_csv(data_file)
    origin = data_file.stem.removeprefix("Test_")
    df_file['origin'] = origin
    df_list.append(df_file)

df = pd.concat(df_list, ignore_index=True)

measurement = "M3_45_2"
quantity = "M3 (g/s)"
plt.figure()
plt.title(f"{quantity} from file {measurement}")
plt.plot('Time (s)', quantity, data=df.query(f"origin == '{measurement}'"))
plt.xlabel('Time (s)')
plt.ylabel(quantity)
plt.minorticks_on()
plt.grid(which='major', color='#dbdada', linestyle='-', alpha=0.7)
plt.grid(which='minor', color='#dbdada', linestyle=':', alpha=0.5)

#%% Integrate

total_mass = {}
for origin, group in df.groupby("origin"):
    clean = group[["Time (s)", "M3 (g/s)"]].dropna()
    total_mass[origin] = float(np.trapezoid(y=clean["M3 (g/s)"], x=clean["Time (s)"]))

#%% Measurements

tare = 0.655
total_mass_measured = {
    'M3_45_1' : 3.800,
    'M3_45_2' : 3.290,
    'M3_90_1' : 3.270,
    'M3_90_2' : 2.735
}

df_cal = pd.DataFrame({
    "Measured (g)": 1000 * (pd.Series(total_mass_measured) - tare),
    "Integrated (g)": pd.Series(total_mass),
})
df_cal["Error (%)"] = 100 * (df_cal["Integrated (g)"] - df_cal["Measured (g)"]) / df_cal["Measured (g)"]

print(df_cal.round(3))