import os
import glob
import re
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
import matplotlib.pyplot as plt
from PIL import Image
import zipfile

# ==========================================================
# PATHS & CONFIG
# ==========================================================

from config import (
    OUTPUT_FOLDER, 
    GEOTIFF_FOLDER, 
    CSV_FOLDER, 
    NODATA_VALUE,
    HYPERION_FOLDER,
    TIFF_PATTERN
)

PIXEL_LOC_FILE = os.path.join(CSV_FOLDER, "pixel_locations.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")

def extract_band_number(filename):
    match = re.search(r"_B(\d{3})_", filename)
    return int(match.group(1)) if match else None

def get_spatial_metadata():
    """Locate Band 1 in raw folder to copy georeferencing metadata."""
    tiff_files = sorted(HYPERION_FOLDER.glob(TIFF_PATTERN))
    first_file = None
    for f in tiff_files:
        if extract_band_number(f.name) == 1:
            first_file = f
            break
    if first_file is None:
        raise FileNotFoundError("Raw Band 1 TIF not found to extract spatial metadata.")
    
    with rasterio.open(first_file) as src:
        meta = src.meta.copy()
        transform = src.transform
        crs = src.crs
    return meta, transform, crs

def reproject_to_wgs84(in_path, out_path):
    """Reproject a GeoTIFF to EPSG:4326 (WGS84 Lat/Lon) for Google Earth compatibility."""
    print(f"Reprojecting {os.path.basename(in_path)} to WGS84 Lat/Lon...")
    with rasterio.open(in_path) as src:
        transform, width, height = calculate_default_transform(
            src.crs, 'EPSG:4326', src.width, src.height, *src.bounds
        )
        metadata = src.meta.copy()
        metadata.update({
            'crs': 'EPSG:4326',
            'transform': transform,
            'width': width,
            'height': height,
            'nodata': NODATA_VALUE
        })
        with rasterio.open(out_path, 'w', **metadata) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs='EPSG:4326',
                    resampling=Resampling.nearest
                )

def make_kmz(geotiff_wgs84_path, kmz_out_path, title, cmap_name, min_val, max_val):
    """Converts a WGS84 GeoTIFF to a KMZ file with a color ramp and transparency."""
    print(f"Creating KMZ overlay for {title}...")
    
    # 1. Read spatial raster data
    with rasterio.open(geotiff_wgs84_path) as src:
        data = src.read(1)
        bounds = src.bounds
        
    # 2. Map data values to RGBA image using matplotlib color map
    data_masked = np.ma.masked_equal(data, NODATA_VALUE)
    
    # Clip and normalize for color mapping
    norm_data = np.clip((data_masked - min_val) / (max_val - min_val), 0, 1)
    
    cmap = plt.get_cmap(cmap_name)
    rgba = cmap(norm_data)
    
    # Set transparent alpha channel (0) where data is NoData
    rgba[data == NODATA_VALUE] = [0, 0, 0, 0]
    
    # Convert float array to 8-bit unsigned integer array for image export
    rgba_img = (rgba * 255).astype(np.uint8)
    
    # Save as PNG
    png_path = kmz_out_path.replace(".kmz", ".png")
    img = Image.fromarray(rgba_img)
    img.save(png_path)
    
    # 3. Write KML file
    kml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Folder>
    <name>{title}</name>
    <GroundOverlay>
      <name>{title} Overlay</name>
      <Icon>
        <href>{os.path.basename(png_path)}</href>
      </Icon>
      <LatLonBox>
        <north>{bounds.top}</north>
        <south>{bounds.bottom}</south>
        <east>{bounds.right}</east>
        <west>{bounds.left}</west>
      </LatLonBox>
    </GroundOverlay>
  </Folder>
</kml>
"""
    kml_path = kmz_out_path.replace(".kmz", ".kml")
    with open(kml_path, "w") as f:
        f.write(kml_content)
        
    # 4. Package KML and PNG into KMZ (a zip file containing them)
    with zipfile.ZipFile(kmz_out_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(kml_path, arcname=os.path.basename(kml_path))
        zipf.write(png_path, arcname=os.path.basename(png_path))
        
    # 5. Clean up temporary uncompressed files
    if os.path.exists(kml_path):
        os.remove(kml_path)
    if os.path.exists(png_path):
        os.remove(png_path)
        
    print(f"KMZ file saved successfully: {kmz_out_path}")

def main():
    print("=" * 70)
    print("RECONSTRUCTING RASTER MAPS AND EXPORTING GEOTIFF & KMZ")
    print("=" * 70)
    
    # 1. Load labels and locations
    print("Loading pixel coordinates and cluster assignments...")
    pixel_df = pd.read_csv(PIXEL_LOC_FILE)
    cluster_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    
    rows = pixel_df["Row"].values
    cols = pixel_df["Column"].values
    clusters = cluster_df["Cluster"].values
    probs = cluster_df["Probability"].values
    
    # 2. Get raster metadata from Band 1
    meta, transform, crs = get_spatial_metadata()
    height = meta["height"]
    width = meta["width"]
    
    # 3. Calculate Copper Prospectivity Score
    # - Cluster 1 (Advanced Argillic Core / Gossan) -> High Prospectivity: Base 9.5 scaled by HDBSCAN probability
    # - Cluster 0 (Phyllic Alteration Halo) -> Medium-High Prospectivity: Base 7.5 scaled by HDBSCAN probability
    # - Cluster -1 (Background / Unaltered Cover) -> Low Prospectivity: Base 1.0
    print("\nCalculating Copper Prospectivity Scores...")
    prospectivity_scores = np.ones(len(clusters), dtype=np.float32) # Default background = 1.0
    
    for idx, c in enumerate(clusters):
        if c == 1:
            prospectivity_scores[idx] = 9.5 * probs[idx]
        elif c == 0:
            prospectivity_scores[idx] = 7.5 * probs[idx]
            
    # 4. Reconstruct 2D arrays
    print(f"\nReconstructing {height} x {width} grids...")
    
    grid_cluster = np.full((height, width), NODATA_VALUE, dtype=np.float32)
    grid_prospectivity = np.full((height, width), NODATA_VALUE, dtype=np.float32)
    
    grid_cluster[rows, cols] = clusters
    grid_prospectivity[rows, cols] = prospectivity_scores
    
    # 5. Save Raw GeoTIFFs (in original UTM projection)
    os.makedirs(GEOTIFF_FOLDER, exist_ok=True)
    
    cluster_tif_path = os.path.join(GEOTIFF_FOLDER, "cluster_map_raw.tif")
    prospectivity_tif_path = os.path.join(GEOTIFF_FOLDER, "copper_prospectivity_raw.tif")
    
    meta.update({
        'dtype': 'float32',
        'nodata': NODATA_VALUE,
        'count': 1
    })
    
    print("\nWriting raw UTM GeoTIFFs...")
    with rasterio.open(cluster_tif_path, 'w', **meta) as dst:
        dst.write(grid_cluster, 1)
    print(f"Saved: {cluster_tif_path}")
        
    with rasterio.open(prospectivity_tif_path, 'w', **meta) as dst:
        dst.write(grid_prospectivity, 1)
    print(f"Saved: {prospectivity_tif_path}")
    
    # 6. Reproject for Google Earth (EPSG:4326)
    cluster_wgs84_path = os.path.join(GEOTIFF_FOLDER, "cluster_map_wgs84.tif")
    prospectivity_wgs84_path = os.path.join(GEOTIFF_FOLDER, "copper_prospectivity_wgs84.tif")
    
    print()
    reproject_to_wgs84(cluster_tif_path, cluster_wgs84_path)
    reproject_to_wgs84(prospectivity_tif_path, prospectivity_wgs84_path)
    
    # 7. Generate KMZ Files
    # For prospectivity: YlOrRd color map (Yellow = Low, Orange = Med, Red = High)
    kmz_prospectivity_path = os.path.join(OUTPUT_FOLDER, "copper_prospectivity.kmz")
    make_kmz(
        geotiff_wgs84_path=prospectivity_wgs84_path,
        kmz_out_path=kmz_prospectivity_path,
        title="Copper Prospectivity Score",
        cmap_name="YlOrRd",
        min_val=1.0,
        max_val=9.0
    )
    
    # For clusters: tab10 categorical color map
    kmz_cluster_path = os.path.join(OUTPUT_FOLDER, "geological_clusters.kmz")
    make_kmz(
        geotiff_wgs84_path=cluster_wgs84_path,
        kmz_out_path=kmz_cluster_path,
        title="Geological Alteration Clusters",
        cmap_name="tab10",
        min_val=-1,
        max_val=1
    )
    
    print("\n" + "=" * 70)
    print("PIPELINE COMPLETED SUCCESSFULLY!")
    print("=" * 70)
    print(f"1. Raw UTM GeoTIFFs:       {GEOTIFF_FOLDER}")
    print(f"2. Google Earth KMZ files: {OUTPUT_FOLDER}")
    print("=" * 70)

if __name__ == "__main__":
    main()
