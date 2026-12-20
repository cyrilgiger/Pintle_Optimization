#%% imports 
from pathlib import Path
import numpy as np
from Functions.lhs_fun import get_dim_from_non_dim_flat_bottom
from Functions.build_pintle_stl import build_pintle_flat_bottom_stl

#%% Design Variables

b_pcr = (0.20, 0.30)          # [-]  , Pintle diameter to chamber diameter ratio (D_p / D_d)
b_N_o = (25,   35)            # [-]  , Number of orifices in each row
b_pdr = (0.175, 0.225)        # [-]  , Pressure drop to chamber pressure ratio (dp / p_c), input for t_a, target for dp_o

# construction dict to get names and bounds arrays
B_DESIGN_VAR = {
    "pcr": b_pcr,
    "N_o": b_N_o,
    "pdr": b_pdr,
}
names_var = tuple(B_DESIGN_VAR)

SCALE = 2/3

#%% Remaining fixed variables

# Pintle Post Values
    # Overall dimensions
wpr = 0.20              # [-]    , Wall thickness to pintle ratio (2*w_p / D_p)
skd = 1.00              # [-]    , Skip distance (L_p / D_p)
    # Fluid Guide 
# tgr = 0.00            # [-]    , Top radius to guide radius ratio r_t / r_g
a_i = 0.00              # [rad]  , Guide injection angle
a_o = 0.531             # [rad]  , Orifice angle
# gpr = 0.00            # [-]    , Guide to pintle ratio (D_p / (2*r_g))
    # Orifices 
rsl = 0.16173           # [-]    , Row seperation distance to pintle length (d_r / L_p)
bf  = 0.65912           # [-]    , Blockage factor
sar = 0.63434           # [-]    , Slit area ratio
art = 1.602             # [-]    , Top orifice aspect ratio (l_t / w_t)
arb = 1.336             # [-]    , Bottom orifice aspect ratio (l_b / w_b)

Cdo = 0.742             # [-]    , LOx orifices discharge coefficient (approx)
roo = 1154.0            # [kg/m3], LOx density
mdo = 1.57              # [kg/s] , LOx mass flow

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
    "skd" :skd,
    "wpr": wpr,
    "a_i": a_i,
    "a_o": a_o,
    "rsl": rsl,
    "bf" : bf,
    "sar": sar,
    "art": art,
    "arb": arb,
    "mdf": mdf,
    "rof": rof,
    "Cdf": Cdf,
    "D_d": D_d,
    "p_c": p_c,
    "L_d": L_d,
    "L_x": L_x,
}

#%% Create orthogonal arrays

parameter_level_matrix = [[0, 0, 0],
                          [0, 1, 1],
                          [1, 0, 1],
                          [1, 1, 0]]

d_dim_list = []

for p_l in parameter_level_matrix:
    l_des = [b_pcr[p_l[0]], b_N_o[p_l[1]], b_pdr[p_l[2]]]
    d_des = dict(zip(names_var, l_des))
    d_dim = get_dim_from_non_dim_flat_bottom(**(d_des | FIXED_INPUTS_GET_DIM))

    # Check if geometry valid
    build_pintle_flat_bottom_stl(**d_dim, output_stl=None)

    d_dim_list.append(d_dim)


#%% Export for solidworks

export_keys = ["L_p", "w_p", "a_o", "N_o", "D_p", "d_r", "l_b", "w_b", "w_t", "l_t", ]

OUT_DIR = Path.cwd() / "SW_Ortho_Arrays"
Path.mkdir(OUT_DIR, exist_ok=True)

for i, d_dim in enumerate(d_dim_list):
    FILE_NAME = f"SE_Ortho_{i:01d}.txt"
    with open(OUT_DIR / FILE_NAME, "w", encoding="utf-8") as f:
        for key in export_keys:
            if key == "N_o":
                f.write(f'"{key}" = {int(d_dim[key])}\n')
            elif key == "a_o":
                f.write(f'"{key}" = {np.degrees(d_dim[key])}\n')
            else:
                f.write(f'"{key}" = {d_dim[key] * SCALE}m\n')
