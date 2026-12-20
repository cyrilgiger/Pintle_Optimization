from dataclasses import dataclass
from pathlib import Path

import cv2
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from cellpose import io, models
from IPython import get_ipython
from matplotlib.colors import ListedColormap
from mpl_toolkits.axes_grid1 import make_axes_locatable
from scipy.ndimage import find_objects
from skimage.feature import blob_log
from skimage.measure import find_contours


# decorator creates init method with all input args of class
@dataclass
class DropletResult:
    img_path: Path
    method: str
    diameters: np.ndarray
    centers: np.ndarray  # shape (N, 2) -> (x, y)
    # Optional heavy stuff for plotting (set to None if keeping results in a list)
    img_orig: np.ndarray | None = None
    img_norm: np.ndarray | None = None
    masks: np.ndarray | None = None
    flows: list | None = None

    def plot(self, save_path: Path | None = None, show: bool = False):
        if self.img_orig is None:
            raise ValueError("Image data was dropped; pass img_orig or plot before clearing.")

        # Preprocessing plot_______________________________________________________________________
        fig, ax = plt.subplots()
        plt.title("Green Channel Pre-Processed")
        im = ax.imshow(self.img_norm)
        plt.minorticks_on()
        plt.grid(which="major", color="#48728B", linestyle="-", alpha=0.7)
        plt.grid(which="minor", color="#48728B", linestyle=":", alpha=0.5)
        if save_path:
            save_path.mkdir(parents=True, exist_ok=True)
            fig.savefig(save_path / (self.img_path.stem + "_preprocessed.png"), dpi=300, bbox_inches="tight")
        if show:
            plt.show()
        plt.close(fig)  # super important in a 100+ image loop

        # Cellpose plots___________________________________________________________________________
        if self.method == "cellpose":
            cyan_cmap = ListedColormap(["cyan"])
            binary_mask = np.where(self.masks > 0, 255.0, np.nan)

            # Plot 1___________________________________________________________
            fig, ax = plt.subplots()
            ax.set_title("Cellpose-SAM (DL)")
            ax.imshow(self.img_orig, zorder=1)
            ax.imshow(binary_mask, cmap=cyan_cmap, zorder=3)
            for d, c in zip(self.diameters, self.centers):
                ax.add_patch(plt.Circle(c, d / 2, color="#01132D", linewidth=1.2, fill=False, zorder=4))
            mask_handle = mpatches.Patch(color="cyan", alpha=0.6, label="Droplet Prediction")
            circle_handle = mlines.Line2D([], [], color="#01132D", linewidth=1.2, label="2D Hydraulic Diameter")
            ax.legend(handles=[mask_handle, circle_handle])
            ax.minorticks_on()
            ax.grid(which="major", color="#3E736E", linestyle="-", alpha=0.7)
            ax.grid(which="minor", color="#3E736E", linestyle=":", alpha=0.5)
            ax.set_aspect("equal", adjustable="box")
            if save_path:
                fig.savefig(save_path / (self.img_path.stem + "_segmented_" + self.method + ".png"), dpi=300, bbox_inches="tight")
            if show:
                plt.show()
            plt.close(fig)

            # Plot 2___________________________________________________________
            fig, ax = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
            # fig.canvas.layout.width = "100%"      # Stretches the widget to fill the full cell width
            # fig.canvas.layout.max_width = "100%"  # Prevents it from ever overflowing past the cell edge
            ax[0].imshow(self.flows[0])
            im = ax[1].imshow(self.flows[2], cmap="magma")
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
            if save_path:
                fig.savefig(save_path / (self.img_path.stem + "_flows_" + self.method + ".png"), dpi=300, bbox_inches="tight")
            if show:
                plt.show()
            plt.close(fig)
            
        elif self.method == "log":
            fig, ax = plt.subplots()
            plt.title('Laplacian of Gaussian (non-DL)')
            ax.imshow(self.img_orig)
            for (bx, by), d in zip(self.centers, self.diameters):
                circ = plt.Circle((bx, by), d/2, color="cyan", linewidth=1.2, fill=False)
                ax.add_patch(circ)
            plt.minorticks_on()
            plt.grid(which="major", color="#3E736E", linestyle="-", alpha=0.7)
            plt.grid(which="minor", color="#3E736E", linestyle=":", alpha=0.5)
            if save_path:
                fig.savefig(save_path / (self.img_path.stem + "_segmented_" + self.method + ".png"), dpi=300, bbox_inches="tight")
            if show:
                plt.show()
            plt.close(fig)

    def drop_arrays(self):
        self.img_orig = self.img_norm = self.masks = self.flows = None


class DropletAnalyzer:
    def __init__(self, method: str = "cellpose", gpu: bool = True):
        self.method = method
        self.model = (
            models.CellposeModel(gpu=gpu, pretrained_model="cpsam_v2")
            if method == "cellpose"
            else None
            )

    def _preprocess(self, img_orig: np.ndarray):
        img = img_orig[:, :, :].astype(np.float32)
        green = img[:, :, 1].astype(np.float32)

        # Kill single-pixel hot/shot noise BEFORE Gaussian smoothing smears it
        green_med = cv2.medianBlur(green, 3)

        # Difference of Gaussians (DoG)
        bg = cv2.GaussianBlur(green_med, (0, 0), sigmaX=15)
        fg = cv2.GaussianBlur(green_med, (0, 0), sigmaX=1.5)
        dog = np.clip(fg - bg, 0, None)

        # Clip the background noise floor using MAD instead of p1=0
        nonzero = dog[dog > 0]
        noise_floor = np.median(nonzero) + 2.0 * 1.4826 * np.median(np.abs(nonzero - np.median(nonzero))) # kinda like saying μ + kσ
        clean = np.clip(dog - noise_floor, 0, None)

        # Normalize using upper percentile only
        p99 = np.percentile(clean[clean > 0], 99) if np.any(clean > 0) else 1.0
        img_norm = np.clip(clean / (p99 + 1e-6), 0, 1).astype(np.float32)
        return img_norm

    def _run_cellpose(self, img_norm: np.ndarray):
            masks, flows, _ = self.model.eval(
            img_norm,
            diameter=12,               # Match actual droplet diameter in px (prevents downsampling)
            normalize=False,
            niter=100,                 # 250 is overkill for 10-15 px droplets
            cellprob_threshold=-1.5,   # Captures the droplet peaks visible at -1.5..0 in flows[2]
            flow_threshold=0.4,        # Relaxed (or None) so small droplets aren't rejected
            min_size=8,
            max_size_fraction=0.01,
            )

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

            return masks, flows, diameters, centers

    def _run_log(self, img_norm: np.ndarray):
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
            threshold=0.1,      # Increase to reject faint out-of-focus haze; decrease to catch dimmer drops
            overlap=0.5,        # Drops overlapping >50% get merged
        )

        # Convert sigma back to pixel radius and diameter
        y, x, sigmas = blobs[:, 0], blobs[:, 1], blobs[:, 2]
        radii = sigmas * np.sqrt(2)
        diameters = 2.0 * radii
        centers = list(zip(x, y))
        return diameters, centers

    def run(self, img_path: Path):
        img_orig = io.imread(str(img_path))
        img_norm = self._preprocess(img_orig)

        if self.method == "cellpose":
            masks, flows, diameters, centers = self._run_cellpose(img_norm=img_norm)
            return DropletResult(img_path, self.method, diameters, centers, img_orig, img_norm, masks, flows)
        
        elif self.method == "log":
            diameters, centers = self._run_log(img_norm=img_norm)
            return DropletResult(img_path, self.method, diameters, centers, img_orig, img_norm)
        else:
            raise ValueError(f"Unknown method: {self.method}")