#%% imports
import cv2
import numpy as np
from cellpose import models, io
import matplotlib.pyplot as plt
from IPython import get_ipython
from matplotlib.colors import ListedColormap
from skimage.feature import blob_log
from mpl_toolkits.axes_grid1 import make_axes_locatable
from skimage.measure import find_contours
from scipy.ndimage import find_objects
import matplotlib.patches as mpatches
import matplotlib.lines as mlines

ipython = get_ipython()
if ipython is not None:
    ipython.run_line_magic("matplotlib", "widget")


#%% Use native resolution (don't crush small droplets with max_resize)

img_orig = io.imread("img_D0/shot_056.png")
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
plt.minorticks_on()
plt.grid(which="major", color="#48728B", linestyle="-", alpha=0.7)
plt.grid(which="minor", color="#48728B", linestyle=":", alpha=0.5)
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

# Calculate equiavalent diameters
diameters = []
centers = []
for label, slices in enumerate(find_objects(masks), start=1):
    if slices is None:
        continue

    crop = np.pad((masks[slices] == label).astype(float), pad_width=1, constant_values=0.0)
    contours = find_contours(crop, level=0.5)

    perimeter = max(np.sum(np.hypot(np.diff(c[:, 0]), np.diff(c[:, 1]))) for c in contours)
    area = np.sum((masks[slices] == label).astype(float))

    diameters.append(4*area / perimeter)

    m = masks[slices] == label
    yc = (np.arange(slices[0].start, slices[0].stop)[:, None] * m).sum() / area
    xc = (np.arange(slices[1].start, slices[1].stop)[None, :] * m).sum() / area

    centers.append((xc, yc))

print(f"Detected droplets: {masks.max()}")

#%% Plot Cellpose-SAM

binary_mask = np.where(masks > 0, 255.0, np.nan)
cyan_cmap = ListedColormap(["cyan"])

fig, ax = plt.subplots()
ax.set_title("Cellpose-SAM (DL)")
ax.imshow(img_orig, zorder=1)
ax.imshow(binary_mask, cmap=cyan_cmap, zorder=3)
for d, c in zip(diameters, centers):
    ax.add_patch(plt.Circle(c, d / 2, color="#01132D", linewidth=1.2, fill=False, zorder=4))
mask_handle = mpatches.Patch(color="cyan", alpha=0.6, label="Droplet Prediction")
circle_handle = mlines.Line2D([], [], color="#01132D", linewidth=1.2, label="2D Hydraulic Diameter")
ax.legend(handles=[mask_handle, circle_handle])
ax.minorticks_on()
ax.grid(which="major", color="#3E736E", linestyle="-", alpha=0.7)
ax.grid(which="minor", color="#3E736E", linestyle=":", alpha=0.5)
ax.set_aspect("equal", adjustable="box")
plt.savefig("plots/cellpose.png",dpi=300,bbox_inches="tight")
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
plt.savefig('plots/laplacian_of_gaussian.png', dpi=300, bbox_inches='tight')
plt.show()