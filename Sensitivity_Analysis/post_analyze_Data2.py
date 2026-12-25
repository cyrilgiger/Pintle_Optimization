#%% imports
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, ConstantKernel, WhiteKernel

from IPython import get_ipython

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

#%% Get data

data_base_dir = Path(__file__).resolve().parent / "Data2"

list_data = []
for case_dir in sorted(data_base_dir.iterdir()):
    list_data.append(pd.read_parquet(case_dir / "results" / "spray_summary.parquet"))

df_y = pd.concat(list_data).set_index("case_id")

df_x_all = pd.read_csv("case_data2.csv")
df_x_all = df_x_all[df_x_all["case_id"].isin(df_y.index)].copy()
df_x = df_x_all.set_index("case_id").filter(regex="^des_")
mu, sig = (df_x.mean(), df_x.std())
df_x_norm = (df_x - mu) / sig

#%% Get and evaluate samples for plotting

d2rd = np.pi / 180.0 

# Pintle Post Values
    # Overall Dimensions
b_pcr = (0.15, 0.30)          # [-]  , Pintle diameter to chamber diameter ratio (D_p / D_d)
    # Orifice Dimensions and Values
b_N_o = (20, 30 + 1)          # [-]  , Number of orifices in each row (+ 1 to ensure equal bin widths with np.floor())
b_a_o = (0.0, 35*d2rd)        # [rad], Orifice angle
b_bf  = (0.50, 0.90)          # [-]  , Blockage factor
b_sar = (0.20, 0.70)          # [-]  , Slit area ratio
b_art = (1.00, 2.00)          # [-]  , Top orifice aspect ratio (l_t / w_t)
b_arb = (1.00, 2.00)          # [-]  , Bottom orifice aspect ratio (l_b / w_b)

# Pressure Values
b_pdr = (0.20, 0.30)          # [-]  , Pressure drop to chamber pressure ratio (dp / p_c), input for t_a, target for dp_o

# construction dict to get names and bounds arrays
B_DESIGN_VAR = {
    "pcr": b_pcr,
    # "gpr": b_gpr,
    "N_o": b_N_o,
    "a_o": b_a_o,
    "bf" : b_bf,
    "sar": b_sar,
    "art": b_art,
    "arb": b_arb,   
    "pdr": b_pdr,
}

names_var = tuple(B_DESIGN_VAR)

#%% Projection Plot

keyx1 = "pcr"
keyx2 = "sar"

keyz = "SMD_mean"

base_case = "case_0030"

# Define model_____________________________________________________________________________________

n_features = df_x.shape[1]
kernel = (ConstantKernel(1.0, (1e-3, 1e3)) 
          * Matern(length_scale=np.ones(n_features), nu=1.5, length_scale_bounds=(1e-5, 1e5)) 
          + WhiteKernel(noise_level=0.1, noise_level_bounds=(1e-5, 1e5)))
model = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
model.fit(df_x_norm.to_numpy(), df_y[keyz].to_numpy())

# Create points____________________________________________________________________________________

grid_res = 50
x_range = np.linspace(B_DESIGN_VAR[keyx1][0], B_DESIGN_VAR[keyx1][1], grid_res)
y_range = np.linspace(B_DESIGN_VAR[keyx2][0], B_DESIGN_VAR[keyx2][1], grid_res)
X1_grid, X2_grid = np.meshgrid(x_range, y_range)
samples_12 = np.column_stack((X1_grid.ravel(), X2_grid.ravel()))

cols = [f"des_{k}" for k in names_var]
base_row = df_x.loc[base_case, cols].to_numpy()

samples_sc = np.tile(base_row, (samples_12.shape[0], 1))
samples_sc[:, names_var.index(keyx1)] = samples_12[:, 0]
samples_sc[:, names_var.index(keyx2)] = samples_12[:, 1]
samples_st = (samples_sc - mu[cols].to_numpy()) / sig[cols].to_numpy()

Z_pred = model.predict(samples_st)
Z_grid = Z_pred.reshape((grid_res, grid_res))

# Plotting_________________________________________________________________________________________

scale = 1e6 if keyz == "SMD_mean" else 1

fig, ax = plt.subplots()
cf = ax.contourf(X1_grid, X2_grid, Z_grid * scale, levels=25, cmap="viridis")
fig.colorbar(cf, ax=ax, label=keyz)
ax.scatter(df_x[f"des_{keyx1}"], df_x[f"des_{keyx2}"], c="black", edgecolors="k", s=20)
ax.scatter(df_x.loc[base_case, f"des_{keyx1}"], df_x.loc[base_case, f"des_{keyx2}"], c="red", marker="*", s=80, label=base_case)
ax.set_xlabel(keyx1)
ax.set_ylabel(keyx2)
ax.legend(loc="upper right")
fig.tight_layout()
fig.savefig(f"img/2proj_{keyz}_{keyx1}_{keyx2}_{base_case}.png", dpi=300, bbox_inches='tight')

#%%

from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.svm import SVR

target = "SMD_mean"
log_toggle = False

if target == "SMD_mean":
    scale = 1e6
elif target == "ox_dp":
    scale = 1e-5
else:
    scale = 1.0

X = df_x[cols].to_numpy()
if log_toggle:
    y = np.log(df_y[target].to_numpy())
else:
    y = df_y[target].to_numpy() * scale

# pipe = make_pipeline(
#     StandardScaler(),
#     RandomForestRegressor(n_estimators=1000, max_depth=None),
# )

# kernel = ConstantKernel() * Matern(length_scale=1.0, nu=0.5) + WhiteKernel(noise_level=0.001)
# # kernel = (ConstantKernel(1.0, (1e-3, 1e3)) 
# #           * Matern(length_scale=np.ones(n_features), nu=1.5, length_scale_bounds=(1e-5, 1e5)) 
# #           + WhiteKernel(noise_level=0.1, noise_level_bounds=(1e-5, 1e5)))

# pipe = make_pipeline(
#     StandardScaler(),
#     GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
# )

pipe = make_pipeline(
    StandardScaler(),
    SVR(kernel='rbf', C=50, gamma=0.1) #  C=2, gamma=0.15
)   

y_loo = cross_val_predict(pipe, X, y, cv=LeaveOneOut(), n_jobs=-1,verbose=False)

r2_loo = r2_score(y, y_loo)

print(f"LOO R^2 ({target}):  {r2_loo:.3f}")

plt.figure()
line = np.linspace(min(np.concat((y,y_loo))), max(np.concat((y,y_loo))), 2)
plt.plot(line, line, color='black', linestyle='--', lw=0.7)
plt.scatter(y,y_loo,s=25, zorder=3)
plt.minorticks_on()
plt.grid(which="major", color="#dbdada", linestyle="-", alpha=0.7)
plt.grid(which="minor", color="#dbdada", linestyle=":", alpha=0.5)
plt.xlabel("Ground Truth")
plt.ylabel("Prediction")

#%% Length Scale Analysis

# Check fitted length scales_______________________________________________________________________
y_names = ['SMD_mean', 'spray_angle_deg', 'uniformity_std', 'ox_dp']
for name in y_names:
    model = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
    model.fit(df_x_norm.to_numpy(), df_y[name].to_numpy())
    length_scales = model.kernel_.k1.k2.length_scale
    print(f"Length scales: {name}")
    for idx in np.argsort(length_scales):
        print(f"    {names_var[idx]}\t: {length_scales[idx]:.3f}")

#%% SHAP Analysis

import shap

target = "SMD_mean"
scale = 1e6 if target == "SMD_mean" else 1.0

model = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
# model = RandomForestRegressor(n_estimators=1000)
model.fit(df_x_norm[cols].to_numpy(), df_y[target].to_numpy() * scale)

X_eval = df_x_norm[cols].to_numpy()

explainer = shap.KernelExplainer(model.predict, X_eval)
shap_values = explainer.shap_values(X_eval)

#%% plot

# Beeswarm plot shows both magnitude AND sign/direction of each parameter
plt.figure()
plt.title(f"Beeswarm plot for {target}", pad=25, fontweight='bold')
shap.summary_plot(shap_values, X_eval, feature_names=names_var)
plt.tight_layout()
plt.savefig(f"img/2Beeswarm_plot_{target}.png", dpi=300, bbox_inches='tight')

#%% Correlation

import seaborn as sns

df_all = pd.concat([df_x[cols].set_axis(names_var, axis=1), df_y[y_names]], axis=1)
corr = df_all.corr(method="spearman")

fig, ax = plt.subplots(figsize=(10, 8), constrained_layout=True)
sns.heatmap(corr, annot=True, fmt=".2f",
    cmap="viridis",
    vmin=-1,
    vmax=1,
    center=0,
    square=True,
    cbar_kws={"shrink": 0.8, "label": "Spearman Correlation"},
    ax=ax,
)

# Divider between design inputs and CFD outputs
n_in = len(names_var)
ax.axhline(n_in, color="black", linewidth=1.5)
ax.axvline(n_in, color="black", linewidth=1.5)
plt.savefig("img/2correlation_matrix.png", dpi=300, bbox_inches='tight')

#%% Optimization

from scipy.optimize import differential_evolution
from Functions.lhs_fun import get_dim_from_non_dim_flat_bottom

# Fit dedicated SMD_mean GP in microns
y_smd_um = df_y["SMD_mean"].to_numpy() * 1e6
model_smd = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
model_smd.fit(df_x_norm[cols].to_numpy(), y_smd_um)

# Box bounds (with N_o upper bound set to 40 for integer search)
bounds = [(20, 30) if k == "N_o" else B_DESIGN_VAR[k] for k in names_var]
integrality = [1 if k == "N_o" else 0 for k in names_var]

mu_vec = mu[cols].to_numpy()
sig_vec = sig[cols].to_numpy()

def obj_smd(x):
    x_norm = ((x - mu_vec) / sig_vec).reshape(1, -1)
    return float(model_smd.predict(x_norm)[0])

res = differential_evolution(
    obj_smd,
    bounds=bounds,
    integrality=integrality,
    seed=42,
    maxiter=10000,
    popsize=20,
    polish=False,
)

best_x = pd.Series(res.x, index=names_var)

best_norm = ((best_x.to_numpy() - mu_vec) / sig_vec).reshape(1, -1)
pred_mu, pred_sig = model_smd.predict(best_norm, return_std=True)

best_cfd_id = df_y["SMD_mean"].idxmin()
best_cfd_val = df_y.loc[best_cfd_id, "SMD_mean"] * 1e6

# Get dimensional values___________________________________________________________________________
# Pintle Post Values
    # Overall dimensions
wpr = 0.15              # [-]    , Wall thickness to pintle ratio (2*w_p / D_p)
skd = 1.00              # [-]    , Skip distance (L_p / D_p)
    # Fluid Guide 
# tgr = 0.00            # [-]    , Top radius to guide radius ratio r_t / r_g
a_i = 0.00              # [rad]  , Guide injection angle
# gpr = 0.00            # [-]    , Guide to pintle ratio (D_p / (2*r_g))
    # Orifices 
Cdo = 0.742             # [-]    , LOx orifices discharge coefficient (approx)
mdo = 1.57              # [kg/s] , LOx mass flow
roo = 1154.0            # [kg/m3], LOx density
rsl = 0.16              # [-]    , Row seperation distance to pintle length (d_r / L_p)

# Fuel Values
Cdf = 0.873             # [-]    , Fuel annulus discharge coefficient
mdf = 1.01              # [kg/s] , Ethanol mass flow rate
rof = 810.0             # [kg/m3], Ethanol density

# Domain Dimensions 
L_d = 85.0e-3           # [m]    , Domain length
D_d = 110.85e-3         # [m]    , Domain diameter
L_x = 10.0e-3           # [m]    , extension of ox and f channels in -x

# Pressure Values
p_c = 20.0e5            # [Pa]   , Chamber pressure

FIXED_INPUTS_GET_DIM = {
    "skd": skd,
    "rsl": rsl,
    "a_i": a_i,
    "wpr": wpr,
    # "tgr": tgr,
    "mdf": mdf,
    "rof": rof,
    "Cdf": Cdf,
    "D_d": D_d,
    "p_c": p_c,
    "L_d": L_d,
    "L_x": L_x,
}

d_des = best_x.to_dict()
d_dim = get_dim_from_non_dim_flat_bottom(**(FIXED_INPUTS_GET_DIM | d_des))

#%% Find output of optimal design

# spray angle model
model_spray = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
model_spray.fit(df_x_norm[cols].to_numpy(), df_y["spray_angle_deg"])
spray_mu, spray_sig = model_spray.predict(best_norm, return_std=True)

# ox pressure drop
model_dp_ox = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
model_dp_ox.fit(df_x_norm[cols].to_numpy(), df_y["ox_dp"])
dp_ox_mu, dp_ox_sig = model_dp_ox.predict(best_norm, return_std=True)

# uniformity
model_uniformity = GaussianProcessRegressor(kernel=kernel, normalize_y=True, n_restarts_optimizer=20)
model_uniformity.fit(df_x_norm[cols].to_numpy(), df_y["uniformity_std"])
uniformity_mu, uniformity_sig = model_uniformity.predict(best_norm, return_std=True)

#%% Print design summary

non_dim_units = {
    "a_i": "rad",
    "N_o": "count",
    "a_o": "rad",
}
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
fuel_dp = p_c * best_x["pdr"]

print("\n" + "=" * 58)
print("OPTIMAL PINTLE DESIGN")
print("=" * 58)
print("\nSMD results")
print(f"  Best CFD case ({best_cfd_id}): {best_cfd_val:.5f} µm")
print(f"  GP optimum prediction:       {pred_mu[0]:.5f} ± {pred_sig[0]:.5f} µm")

print("\nPredicted performance")
print(f"  Spray angle:             {spray_mu[0]:.5g} ± {spray_sig[0]:.5f} deg")
print(f"  Oxidizer pressure drop:  {dp_ox_mu[0]/1e5:.5g} ± {dp_ox_sig[0]/1e5:.5f} bar")
print(f"  Uniformity standard dev: {uniformity_mu[0]:.5g} ± {uniformity_sig[0]:.5g} [-]")

print("\nNon-dimensional design variables")
for name, value in best_x.items():
    unit = non_dim_units.get(name, "-")
    print(f"  {name:>4}  {value:>12.5g}  [{unit}]")

print("\nDimensional geometry")
for name, value in d_dim.items():
    unit = dim_units[name]
    print(f"  {name:>4}  {value:>12.5g}  [{unit}]")

print("\nFuel pressure drop")
print(f"  {fuel_dp:.5g} Pa ({fuel_dp / 1e5:.5g} bar)")
print("=" * 58)

#%% Export dim for solidworks

export_keys = ["L_p", "a_o", "N_o", "D_p", "d_r", "l_b", "w_b", "w_t", "l_t"]

with open("solidworks_equations.txt", "w", encoding="utf-8") as f:
    for key in export_keys:
        if key == "N_o":
            f.write(f'"{key}" = {int(d_dim[key])}\n')
        elif key == "a_o":
            f.write(f'"{key}" = {np.degrees(d_dim[key])}\n')
        else:
            f.write(f'"{key}" = {d_dim[key]}{dim_units[key]}\n')
