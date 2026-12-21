#%% imports
import numpy as np
import pandas as pd
from pathlib import Path
from IPython import get_ipython
from Functions.DropletDetectorModule import DropletAnalyzer, DropletResult

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")

#%% Define target

data_name = "img_D2_2"

DATA_ROOT = Path(__file__).parent

DATA_DIR = DATA_ROOT / data_name
IMG_SAVE_DIR = DATA_ROOT / (data_name + "_proc")
DAT_SAVE_DIR = DATA_ROOT / "droplet_data"

DAT_SAVE_DIR.mkdir(exist_ok=True)

#%% Run processing

analyzer = DropletAnalyzer(method="cellpose", gpu=True)

df_list = []
for img_path in sorted((DATA_DIR).glob("shot_*.png")):
    print(f"Processing: {img_path.stem}")
    
    res = analyzer.run(img_path)
    res.plot(save_path = IMG_SAVE_DIR)
    centers = np.asarray(res.centers).reshape(-1, 2)
    df = pd.DataFrame({
        "src": img_path.stem,
        "d": res.diameters,
        "x": centers[:, 0],
        "y": centers[:, 1],
    })
    df_list.append(df)
    res.drop_arrays()

df_all = pd.concat(df_list, ignore_index=True)
df_all.to_csv(DAT_SAVE_DIR / f"{data_name}_{analyzer.method}.csv", index=False)
