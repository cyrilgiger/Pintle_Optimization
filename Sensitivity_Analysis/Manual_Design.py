#%% imports
import numpy as np
import pandas as pd
from pathlib import Path
from IPython import get_ipython
from Functions.lhs_fun import get_dim_from_non_dim_flat_bottom
from Functions.build_pintle_stl import build_pintle_flat_bottom_stl
from sklearn.svm import SVR

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

rad = np.radians

#%% Inputs

# Pintle geometry (non-dim)
    # Base geometry
pcr = 0.22      # [-]    , Pintle diameter to chamber diameter ratio (D_p / D_d)
skd = 1.00      # [-]    , Skip distance (L_p / D_p)
wpr = 0.197     # [-]    , Wall thickness to pintle ratio (2*w_p / D_p)
    # Orifices
sar = 0.25      # [-]    , Slit area ratio
bf  = 0.71      # [-]    , Blockage factor
a_o = rad(5.0)  # [rad]  , Orifice angle
art = 1.6       # [-]    , Top orifice aspect ratio (l_t / w_t)
arb = 1.1       # [-]    , Bottom orifice aspect ratio (l_b / w_b)
rsl = 0.16      # [-]    , Row seperation distance to pintle length (d_r / L_p)

# Pressure values
pdro = 0.23     # [-]    , Ox pressure drop
pdrf = 0.23     # [-]    , Fuel pressure drop

# Propellant properties
    # Mass flow rates
mdo = 1.57      # [kg/s] , LOx mass flow
mdf = 1.01      # [kg/s] , Ethanol mass flow rate
    # Densities
roo = 1154.0    # [kg/m3], LOx density
rof = 810.0     # [kg/m3], Ethanol density

# Discharge coefficients
Cdf = 0.873     # [-]    , Fuel annulus discharge coefficient
Cdo = 0.742     # [-]    , LOx orifices discharge coefficient (approx)

# Dimensional domain values
p_c = 20e5      # [Pa]   , Chamber pressure
D_d = 110.85e-3 # [m]    , Domain / Chamber diameter
L_d = 85.0e-3   # [m]    , Domain length
L_x = 10.0e-3   # [m]    , extension of ox and f channels in -x

#%% Train models for dp_ox and spray angle prediction (ish)

# Import data______________________________________________________________________________________
ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "Data2"

list_data = []
for case_dir in sorted(DATA_DIR.iterdir()):
    list_data.append(pd.read_parquet(case_dir / "results" / "spray_summary.parquet"))

df_y = pd.concat(list_data).set_index("case_id")

df_x_all = pd.read_csv(ROOT_DIR / "case_data2.csv")
df_x_all = df_x_all[df_x_all["case_id"].isin(df_y.index)].copy()
df_x = df_x_all.set_index("case_id").filter(regex="^des_")
mu, sig = (df_x.mean(), df_x.std())
df_x_norm = (df_x - mu) / sig

# Train ox dp predictor____________________________________________________________________________
cols = [c for c in df_x.columns if "des_" in c] 
m_dpo = SVR(kernel='rbf', C=2, gamma=0.12)
m_dpo.fit(df_x_norm[cols].to_numpy(), df_y["ox_dp"])

# Train spray angle predictor______________________________________________________________________
m_ang = SVR(kernel='rbf', C=50, gamma=0.1)
m_ang.fit(df_x_norm[cols].to_numpy(), df_y["spray_angle_deg"])

#%% Analytical calculations

# Convert to dimensional___________________________________________________________________________
dpf = p_c * pdrf
dpo = p_c * pdro
D_p = pcr * D_d

# Calculculate required areas______________________________________________________________________
A_f = mdf / (Cdf * np.sqrt(2 * rof * dpf))
A_o = mdo / (Cdo * np.sqrt(2 * roo * dpo))

# Determine number of Ox holes_____________________________________________________________________
K = np.sqrt((sar * (art + np.pi/4 - 1)) / ((1-sar)*(arb + np.pi/4 - 1)))

N_o = np.floor((arb - 1 + np.pi / 4) * (K/(1+K) * np.pi * D_p * bf)**2 / (sar * A_o))

# Convert non-dimensional inputs___________________________________________________________________
d_get_dim = {
    "skd": skd,
    "rsl": rsl,
    "wpr": wpr,
    "mdf": mdf,
    "rof": rof,
    "Cdf": Cdf,
    "D_d": D_d,
    "p_c": p_c,
    "L_d": L_d,
    "L_x": L_x,
    "a_i": 0.0,
    "pcr": pcr,
    "N_o": N_o,
    "a_o": a_o,
    "bf" : bf,
    "sar": sar,
    "art": art,
    "arb": arb,   
    "pdr": pdrf,
}
d_dim = get_dim_from_non_dim_flat_bottom(**d_get_dim)

bf_r = N_o * (d_dim['w_t'] + d_dim['w_b']) / (np.pi * d_dim['D_p'])

print("Dimensional geometry:")
for k, v in d_dim.items():
    print(f"    {k} : {v:.5g}")

# Calculate spray angles___________________________________________________________________________
# Fluid velocities
v_o = mdo / (A_o * roo)
v_f = mdf / (A_f * rof)

# TMR
tmr = (np.cos(a_o) * mdo * v_o) / (np.sin(a_o) * mdo * v_o + mdf * v_f)

# LMR
mdf_eq_t = d_dim['w_t'] / (np.pi * d_dim['D_p']) * mdf
mdf_eq_b = d_dim['w_b'] / (np.pi * d_dim['D_p']) * mdf
mdo_eq_t = (1 - sar) / N_o * mdo
mdo_eq_b = sar / N_o * mdo
lmr_t = (np.cos(a_o) * mdo_eq_t * v_o) / (np.sin(a_o) * mdo_eq_t * v_o + mdf_eq_t * v_f)
lmr_b = (np.cos(a_o) * mdo_eq_b * v_o) / (np.sin(a_o) * mdo_eq_b * v_o + mdf_eq_b * v_f)

# Angles
alpha = np.acos(1 / (1 + lmr_t)) * 180 / np.pi
beta = np.acos(1 / (1 + lmr_b)) * 180 / np.pi

# Predict dp ox and momentum spray angle___________________________________________________________
X = pd.DataFrame([{c: d_get_dim[c.removeprefix("des_")] for c in cols}])
X_norm = (X - mu[cols]) / sig[cols]

dpo_pred = m_dpo.predict(X_norm.to_numpy())
ang_pred = m_ang.predict(X_norm.to_numpy())

# Performance print________________________________________________________________________________
print("\nPerformance summary:")
print(f"    N_o       : {int(N_o)}")
print(f"    bf_actual : {bf_r:.4f}   (target: {bf:.4f})")
print(f"    A_f       : {A_f * 1e6:.3f} mm²")
print(f"    A_o       : {A_o * 1e6:.3f} mm²")
print(f"    v_f       : {v_f:.2f} m/s")
print(f"    v_o       : {v_o:.2f} m/s")
print(f"    TMR       : {tmr:.4f}")
print(f"    LMR_t     : {lmr_t:.4f}   | alpha : {alpha:.2f} deg")
print(f"    LMR_b     : {lmr_b:.4f}   | beta  : {beta:.2f} deg")
print(f"    dp_o_ana  : {dpo / 1e5:.3f} bar")
print(f"    dp_o_pred : {dpo_pred[0] / 1e5:.3f} bar")  # drop '/ 1e5' if ox_dp in df_y is already in bar or [-]
print(f"    ang_pred  : {ang_pred[0]:.2f} deg")

#%% Export csv summary

d_out = d_get_dim | {f"geo_{k}": v for k, v in d_dim.items()}
d_out.update({
    "Cdo": Cdo, "roo": roo, "mdo": mdo, 
    "rof": rof, "mdf": mdf, "p_c": p_c
})

df_out = pd.DataFrame([d_out])
df_out.insert(0, "case_id", "case_0000")
df_out.to_csv("case_data3.csv", index=False)

#%% Export dim for solidworks

dim_units = {
    "D_p": "m",
    "L_p": "m",
    "r_g": "m",
    "r_t": "m",
    "w_p": "m",
    "a_i": "rad",
    "w_t": "m",
    "l_t": "m",
    "w_b": "m",
    "l_b": "m",
    "d_r": "m",
    "t_a": "m",
    "a_o": "rad",
    "N_o": "count",
    "D_d": "m",
    "L_d": "m",
    "L_x": "m",
}

export_keys = ["L_p", "a_o", "N_o", "D_p", "d_r", "l_b", "w_b", "w_t", "l_t"]

with open("solidworks_equations.txt", "w", encoding="utf-8") as f:
    for key in export_keys:
        if key == "N_o":
            f.write(f'"{key}" = {int(d_dim[key])}\n')
        elif key == "a_o":
            f.write(f'"{key}" = {np.degrees(d_dim[key])}\n')
        else:
            f.write(f'"{key}" = {d_dim[key]}{dim_units[key]}\n')

#%% Create stl

d_dim['N_o'] = int(d_dim['N_o'])
build_pintle_flat_bottom_stl(**d_dim, output_stl=ROOT_DIR / "cases3" / "stl" / "case_0000.stl")