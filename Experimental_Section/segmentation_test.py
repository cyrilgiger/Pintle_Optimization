#%% imports
import cv2
import numpy as np
from cellpose import models, io
import matplotlib.pyplot as plt
from IPython import get_ipython
from matplotlib.colors import ListedColormap
from skimage.feature import blob_log
from mpl_toolkits.axes_grid1 import make_axes_locatable

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")


#%% Use native resolution (don't crush small droplets with max_resize)

img_orig = io.imread("img4/shot_003.png")
img = img_orig[:, :, :].astype(np.float32)

#%% Dehaze and normalize image

green = img[:, :, 1].astype(np.float32)

# 2. Kill single-pixel hot/shot noise BEFORE Gaussian smoothing smears it
green_med = cv2.medianBlur(green, 3)

# 3. Difference of Gaussians (DoG)
bg = cv2.GaussianBlur(green_med, (0, 0), sigmaX=15)
fg = cv2.GaussianBlur(green_med, (0, 0), sigmaX=1.5)
dog = np.clip(fg - bg, 0, None)

# 4. Clip the background noise floor using MAD instead of p1=0
nonzero = dog[dog > 0]
noise_floor = np.median(nonzero) + 2.0 * 1.4826 * np.median(np.abs(nonzero - np.median(nonzero))) # kinda like saying μ + kσ
clean = np.clip(dog - noise_floor, 0, None)

# 5. Normalize using upper percentile only
p99 = np.percentile(clean[clean > 0], 99) if np.any(clean > 0) else 1.0
img_norm = np.clip(clean / (p99 + 1e-6), 0, 1).astype(np.float32)

fig, ax = plt.subplots()
plt.title("Green Channel Pre-Processed")
im = ax.imshow(img_norm)
plt.show()

#%% DL blob segmentation

model = models.CellposeModel(gpu=True, pretrained_model="cpsam_v2")

masks, flows, styles = model.eval(
    img_norm,
    diameter=12,               # Match actual droplet diameter in px (prevents downsampling)
    normalize=False,
    niter=100,                 # 250 is overkill for 10-15 px droplets
    cellprob_threshold=-1.5,   # Captures the droplet peaks visible at -1.5..0 in flows[2]
    flow_threshold=0.4,        # Relaxed (or None) so small droplets aren't rejected
    min_size=8,
    max_size_fraction=0.01,
)

print(f"Detected droplets: {masks.max()}")

binary_mask = np.where(masks > 0, 255.0, np.nan)
cyan_cmap = ListedColormap(["cyan"])

plt.figure()
plt.title("Cellpose-SAM (DL)")
plt.imshow(img_orig, zorder=1)
plt.imshow(binary_mask, cmap=cyan_cmap, alpha=0.6, zorder=3)  # tweak alpha to taste
plt.minorticks_on()
plt.grid(which="major", color="#3E736E", linestyle="-", alpha=0.7)
plt.grid(which="minor", color="#3E736E", linestyle=":", alpha=0.5)
plt.gca().set_aspect("equal", adjustable="box")
plt.show()

fig, ax = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
# fig.canvas.layout.width = "100%"      # Stretches the widget to fill the full cell width
# fig.canvas.layout.max_width = "100%"  # Prevents it from ever overflowing past the cell edge
ax[0].imshow(flows[0])
im = ax[1].imshow(flows[2], cmap="magma")

div0 = make_axes_locatable(ax[0])
cax0 = div0.append_axes("right", size="5%", pad=0.08)
cax0.set_visible(False)

div1 = make_axes_locatable(ax[1])
cax1 = div1.append_axes("right", size="5%", pad=0.08)
fig.colorbar(im, cax=cax1)

for a in ax:
    a.minorticks_on()
    a.set_axisbelow(False)
    a.grid(which="major", color="#2B145E", linestyle="-", alpha=0.7)
    a.grid(which="minor", color="#2B145E", linestyle=":", alpha=0.5)
plt.show()

#%% Non-DL laplacian of gaussian based detection

# Convert expected droplet diameter range (in pixels) to LoG sigma
min_diam, max_diam = 4.0, 25.0
min_sigma = (min_diam / 2.0) / np.sqrt(2)
max_sigma = (max_diam / 2.0) / np.sqrt(2)

# Returns (y, x, sigma) for each detec  ted droplet
blobs = blob_log(
    img_norm,
    min_sigma=min_sigma,
    max_sigma=max_sigma,
    num_sigma=12,       # Scale steps between min and max
    threshold=0.1,     # Increase to reject faint out-of-focus haze; decrease to catch dimmer drops
    overlap=0.5,        # Drops overlapping >50% get merged
)

# Convert sigma back to pixel radius and diameter
y, x, sigmas = blobs[:, 0], blobs[:, 1], blobs[:, 2]
radii = sigmas * np.sqrt(2)
diameters = 2.0 * radii

print(f"Detected droplets: {len(blobs)}")

fig, ax = plt.subplots()
plt.title('Laplacian of Gaussian (non-DL)')
ax.imshow(img_orig)
for bx, by, r in zip(x, y, radii):
    circ = plt.Circle((bx, by), r, color="cyan", linewidth=1.2, fill=False)
    ax.add_patch(circ)
plt.minorticks_on()
plt.grid(which="major", color="#3E736E", linestyle="-", alpha=0.7)
plt.grid(which="minor", color="#3E736E", linestyle=":", alpha=0.5)
plt.show()