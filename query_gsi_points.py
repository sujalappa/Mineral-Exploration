"""
query_gsi_points.py
===================
Queries the mineral index values at the GSI geochemical sample coordinates
shown on the geology map. Compares high-copper locations to low-copper locations
and our Bothali target points.
"""

import os
import numpy as np
import pandas as pd
import rasterio
import rasterio.warp
import re
from pathlib import Path

# Config and folders
HYPERION_FOLDER = Path(r"C:\Users\sujal\Downloads\COPPER_HYPERSPECTRAL\area1")
TIFF_PATTERN = "*_B*_L1GST.TIF"
CSV_FOLDER = r"C:\Users\sujal\Desktop\GEO AI\Hyperion_Index_Calculator\outputs_area1\CSV"

MINERAL_INDICES_FILE = os.path.join(CSV_FOLDER, "mineral_indices.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")
PIXEL_LOC_FILE = os.path.join(CSV_FOLDER, "pixel_locations.csv")

# GSI Geochemical sample coordinates estimated from the map grid
gsi_points = [
    # Known High Copper Zone (Blue/Purple zone: 57 - 87 ppm)
    {"name": "G-100 (High Cu)", "lat": 20.443056, "lon": 79.568056, "zone": "High Cu (69-87 ppm)"},
    {"name": "G-89 (High Cu)", "lat": 20.446667, "lon": 79.568056, "zone": "High Cu (69-87 ppm)"},
    {"name": "G-101 (High Cu)", "lat": 20.443056, "lon": 79.565278, "zone": "High Cu (69-87 ppm)"},
    
    # Medium Copper Zone (Orange/Peach zone: 42 - 49 ppm)
    {"name": "G-32 (Med Cu)", "lat": 20.456944, "lon": 79.540278, "zone": "Med Cu (42-49 ppm)"},
    {"name": "GS-10 (Med Cu)", "lat": 20.460278, "lon": 79.543611, "zone": "Med Cu (42-49 ppm)"},
    
    # Low Copper Zone / Gneiss Background (< 33 ppm)
    {"name": "GS-2 (Low Cu/Gneiss)", "lat": 20.480556, "lon": 79.522778, "zone": "Low Cu (<33 ppm)"},
    {"name": "G-142 (Low Cu/Gneiss)", "lat": 20.444444, "lon": 79.525000, "zone": "Low Cu (<33 ppm)"},
    
    # Our Quartz Vein Targets (for comparison)
    {"name": "b10h (Quartz Vein Target)", "lat": 20.484255, "lon": 79.532217, "zone": "Target (Quartz Vein)"},
    {"name": "b10i (Quartz Vein Target)", "lat": 20.473451, "lon": 79.536344, "zone": "Target (Quartz Vein)"}
]

def extract_band_number(filename):
    match = re.search(r"_B(\d{3})_", filename)
    return int(match.group(1)) if match else None

def get_spatial_metadata():
    tiff_files = sorted(HYPERION_FOLDER.glob(TIFF_PATTERN))
    for f in tiff_files:
        if extract_band_number(f.name) == 1:
            with rasterio.open(f) as src:
                return src.transform, src.crs
    raise FileNotFoundError("Band 1 not found.")

def main():
    print("=" * 70)
    print("COMPARING GSI GEOCHEMICAL ANOMALIES TO HYPERSPECTRAL MINERAL INDICES")
    print("=" * 70)
    
    # Load metadata and datasets
    print("Loading datasets (this may take a few seconds due to file size)...")
    minerals_df = pd.read_csv(MINERAL_INDICES_FILE)
    cluster_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    pixel_df = pd.read_csv(PIXEL_LOC_FILE)
    transform, crs = get_spatial_metadata()
    
    # Get all pixel coordinates in lat/lon
    print("Pre-computing coordinates for all pixels...")
    r_vals = pixel_df["Row"].values
    c_vals = pixel_df["Column"].values
    xs, ys = rasterio.transform.xy(transform, r_vals, c_vals)
    all_lons, all_lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
    all_lats = np.array(all_lats)
    all_lons = np.array(all_lons)
    
    # Query each point
    results = []
    for pt in gsi_points:
        distances = np.sqrt((all_lats - pt["lat"])**2 + (all_lons - pt["lon"])**2)
        idx = np.argmin(distances)
        dist_m = distances[idx] * 111000  # approx meters
        
        # Get mineral index properties
        minerals = minerals_df.iloc[idx].to_dict()
        cluster = int(cluster_df.iloc[idx]["Cluster"])
        prob = float(cluster_df.iloc[idx]["Probability"])
        
        row_data = {
            "Point Name": pt["name"],
            "Zone": pt["zone"],
            "Input Lat": pt["lat"],
            "Input Lon": pt["lon"],
            "Pixel Lat": all_lats[idx],
            "Pixel Lon": all_lons[idx],
            "Dist (m)": round(dist_m, 1),
            "Cluster": cluster,
            "HDBSCAN Prob": prob
        }
        row_data.update(minerals)
        results.append(row_data)
        
    # Save comparison to CSV
    out_df = pd.DataFrame(results)
    out_path = r"C:\Users\sujal\Desktop\GEO AI\Hyperion_Index_Calculator\outputs_bothali\gsi_validation_comparison.csv"
    out_df.to_csv(out_path, index=False)
    print(f"\nComparison results saved to: {out_path}")
    
    # Print key mineral indices for comparison
    print("\n" + "=" * 110)
    print(f"{'GEOCHEMICAL VS HYPERSPECTRAL MINERAL COMPARISON TABLE':^110}")
    print("=" * 110)
    
    comp_cols = ["Point Name", "Zone", "Cluster", "Sericite", "Gossan", "Clay Minerals", "Ferric Oxides", "Alunite/Kaolinite/Pyrophyllite", "Carbonate/Chlorite/Epidote", "NDVI"]
    summary_df = out_df[comp_cols].copy()
    
    pd.set_option('display.max_columns', 15)
    pd.set_option('display.width', 1000)
    pd.set_option('display.float_format', lambda x: '%.4f' % x)
    print(summary_df)
    print("=" * 110)

if __name__ == "__main__":
    main()
