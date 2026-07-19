import re
import numpy as np
import rasterio
import rasterio.warp
from tqdm import tqdm

from config import (
    HYPERION_FOLDER,
    TIFF_PATTERN,
    EXPECTED_BANDS,
    POLYGON_COORDS
)


# ==========================================================
# Extract Band Number
# ==========================================================

def extract_band_number(filename):

    match = re.search(r"_B(\d{3})_", filename)

    if match is None:
        return None

    return int(match.group(1))


# ==========================================================
# Load Hyperion Cube (VALID PIXELS ONLY)
# ==========================================================

def load_hyperion_cube():

    print("=" * 70)
    print("Searching Hyperion Bands...")
    print("=" * 70)

    tiff_files = sorted(HYPERION_FOLDER.glob(TIFF_PATTERN))

    if len(tiff_files) != EXPECTED_BANDS:
        raise Exception(
            f"Expected {EXPECTED_BANDS} bands but found {len(tiff_files)}"
        )

    # ------------------------------------------------------
    # Read Band 1
    # ------------------------------------------------------

    first_file = None

    for f in tiff_files:

        if extract_band_number(f.name) == 1:
            first_file = f
            break

    if first_file is None:
        raise Exception("Band 1 not found.")

    with rasterio.open(first_file) as src:

        band1 = src.read(1).astype(np.float32)

        meta = src.meta.copy()

        transform = src.transform

        crs = src.crs

    # ------------------------------------------------------
    # VALID PIXEL MASK (Cropped to Polygon Boundary or Full Scene)
    # ------------------------------------------------------
    import os
    use_full_scene = os.environ.get("USE_FULL_SCENE", "False").lower() in ("true", "1", "yes")
    
    # Get active non-zero pixels
    initial_mask = band1 > 0
    
    if use_full_scene:
        print("\n[FULL-SCENE MODE] Bypassing polygon mask to process entire Hyperion scene...")
        mask = initial_mask
        rows, cols = np.where(mask)
        n_valid = len(rows)
        print(f"Valid Pixels in Full Scene: {n_valid:,}")
    else:
        print("\nApplying target KML polygon mask (Sawti Maam area 1)...")
        from matplotlib.path import Path
        
        poly_path = Path(POLYGON_COORDS)
        all_rows, all_cols = np.where(initial_mask)
        
        # Vectorized conversion to UTM coords
        xs, ys = rasterio.transform.xy(transform, all_rows, all_cols)
        
        # Vectorized conversion to WGS84 GPS coords
        lons, lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
        
        # Filter points inside the polygon
        points = np.column_stack((lons, lats))
        inside_mask = poly_path.contains_points(points)
        
        # Create final mask
        mask = np.zeros_like(band1, dtype=bool)
        mask[all_rows[inside_mask], all_cols[inside_mask]] = True
        
        rows, cols = np.where(mask)
        n_valid = len(rows)
        print(f"Valid Pixels inside Polygon: {n_valid:,}")

    # ------------------------------------------------------
    # Allocate Radiance Matrix
    # ------------------------------------------------------

    radiance = np.zeros(
        (n_valid, EXPECTED_BANDS),
        dtype=np.float32
    )

    print("\nBuilding Radiance Matrix...\n")

    # ------------------------------------------------------
    # Read Every Band
    # ------------------------------------------------------

    for file in tqdm(tiff_files):

        band_no = extract_band_number(file.name)

        with rasterio.open(file) as src:

            img = src.read(1).astype(np.float32)

            scale = 40.0 if band_no <= 70 else 80.0

            radiance[:, band_no - 1] = img[mask] / scale

    # ------------------------------------------------------

    print("\nDone.")

    print()

    print("Radiance Matrix Shape :", radiance.shape)

    mem = radiance.nbytes / (1024 ** 3)

    print(f"Memory Used : {mem:.2f} GB")

    print("=" * 70)

    return (
        radiance,
        rows,
        cols,
        mask,
        meta,
        transform,
        crs
    )


# ==========================================================
# TEST
# ==========================================================

if __name__ == "__main__":

    (
        radiance,
        rows,
        cols,
        mask,
        meta,
        transform,
        crs
    ) = load_hyperion_cube()

    print()

    print("First Pixel Spectrum")

    print(radiance[0])

    print()

    print("First Pixel Location")

    print(rows[0], cols[0])

    print()

    print("Bands :", radiance.shape[1])

    print("Valid Pixels :", radiance.shape[0])