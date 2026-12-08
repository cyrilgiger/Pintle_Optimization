#%% imports
import numpy as np
import matplotlib.pyplot as plt
import CoolProp.CoolProp as CP
from IPython import get_ipython

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

#%% inputs

D_p_ratio = np.linspace(0.25, 1, 100)

md_o_r = 1.57
md_f_r = 1.01

ro_o_r = 1154.0
ro_f_r = 810.0

ro_o_w = 1000
ro_f_w = 1000

si_o_r = CP.PropsSI('surface_tension', 'T', 90, 'Q', 0, 'O2')
si_f_r = CP.PropsSI('surface_tension', 'T', 360, 'Q', 0, 'Ethanol')

si_o_w = CP.PropsSI('surface_tension', 'T', 290, 'Q', 0, 'Water')
si_f_w = CP.PropsSI('surface_tension', 'T', 290, 'Q', 0, 'Water')

#%% calc

md_o_w_we = np.sqrt((ro_o_w * si_o_w) / (ro_o_r * si_o_r)) * md_o_r * D_p_ratio**1.5
md_f_w_we = np.sqrt((ro_f_w * si_f_w) / (ro_f_r * si_f_r)) * md_f_r * D_p_ratio**1.5
md_o_w_mo = np.sqrt(ro_o_r / ro_o_w) * D_p_ratio * md_o_r
md_f_w_mo = np.sqrt(ro_f_r / ro_f_w) * D_p_ratio * md_f_r


plt.figure()
plt.title('Required Mass Flows vs. Test Setup Scale')
plt.plot(D_p_ratio, md_o_w_we, label=r'$\dot m_{H_2O,ox,We}$')
plt.plot(D_p_ratio, md_f_w_we, label=r'$\dot m_{H_2O,fuel,We}$')
plt.plot(D_p_ratio, md_o_w_mo, label=r'$\dot m_{H_2O,ox,Mom.}$')
plt.plot(D_p_ratio, md_f_w_mo, label=r'$\dot m_{H_2O,fuel,Mom.}$')
plt.legend()
plt.xlabel(r'$D_{p,H_2O} / D_{p}$')
plt.ylabel(r'$\dot m$ [kg/s]')
plt.minorticks_on()
plt.grid(which='major', color='#dbdada', linestyle='-', alpha=0.7)
plt.grid(which='minor', color='#dbdada', linestyle=':', alpha=0.5)
plt.tight_layout()
plt.show()