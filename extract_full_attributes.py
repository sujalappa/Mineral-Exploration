"""
extract_full_attributes.py
===========================
Extracts the complete mineral index attribute table for all 10 copper targets.
Includes ALL computed indices for expert cross-checking.
"""

import os
import numpy as np
import pandas as pd
import rasterio
import rasterio.warp
from matplotlib.path import Path

from config import OUTPUT_FOLDER, CSV_FOLDER, HYPERION_FOLDER, TIFF_PATTERN, POLYGON_COORDS
import re

# Paths
MINERAL_INDICES_FILE = os.path.join(CSV_FOLDER, "mineral_indices.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")
PIXEL_LOC_FILE = os.path.join(CSV_FOLDER, "pixel_locations.csv")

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
    print("EXTRACTING FULL ATTRIBUTE TABLE FOR ALL COPPER TARGETS")
    print("=" * 70)
    
    # Load data
    minerals_df = pd.read_csv(MINERAL_INDICES_FILE)
    cluster_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    pixel_df = pd.read_csv(PIXEL_LOC_FILE)
    transform, crs = get_spatial_metadata()
    
    # Auto-labeler scoring
    from auto_labeler import auto_label_clusters
    cluster_labels = auto_label_clusters()
    
    clusters = cluster_df["Cluster"].values
    probs = cluster_df["Probability"].values
    
    # Compute scores (same logic as generate_interactive_targets.py)
    scores = np.ones(len(clusters), dtype=np.float32)
    cluster_grading = {}
    for cid, info in cluster_labels.items():
        grading_vals = np.zeros(len(clusters), dtype=np.float32)
        for idx_name in info["grading_indices"]:
            if idx_name in minerals_df.columns:
                grading_vals += minerals_df[idx_name].values
        g_min = np.min(grading_vals)
        g_max = np.max(grading_vals)
        g_max = g_max if g_max > g_min else g_min + 1e-12
        cluster_grading[cid] = {"vals": grading_vals, "min": g_min, "max": g_max, "base": info["base_score"], "range": info["score_range"]}
    
    for idx, c in enumerate(clusters):
        if c in cluster_grading:
            g = cluster_grading[c]
            norm_val = (g["vals"][idx] - g["min"]) / (g["max"] - g["min"])
            scores[idx] = g["base"] + g["range"] * norm_val
        else:
            scores[idx] = 1.0
    
    # Add metadata
    minerals_df["Score"] = scores
    minerals_df["Cluster"] = clusters
    minerals_df["Probability"] = probs
    minerals_df["Row"] = pixel_df["Row"]
    minerals_df["Column"] = pixel_df["Column"]
    
    # Filter non-noise
    candidates_df = minerals_df[minerals_df["Cluster"] != -1].copy()
    
    # Convert to lat/lon
    r_vals = candidates_df["Row"].values
    c_vals = candidates_df["Column"].values
    xs, ys = rasterio.transform.xy(transform, r_vals, c_vals)
    lons, lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
    candidates_df["Lon"] = lons
    candidates_df["Lat"] = lats
    
    # Filter by polygon
    poly_path = Path(POLYGON_COORDS)
    points = np.column_stack((lons, lats))
    inside_mask = poly_path.contains_points(points)
    filtered_df = candidates_df[inside_mask].copy()
    
    # Top 10 by score
    targets_df = filtered_df.sort_values(by="Score", ascending=False).head(10)
    
    # Add DMS coordinates
    def decimal_to_dms(dec, is_lat):
        direction = 'N' if is_lat else 'E'
        if dec < 0:
            direction = 'S' if is_lat else 'W'
            dec = abs(dec)
        degrees = int(dec)
        minutes = int((dec - degrees) * 60)
        seconds = round((dec - degrees - minutes/60) * 3600, 2)
        return f"{degrees}°{minutes}'{seconds}\"{direction}"
    
    targets_df["Latitude (DMS)"] = targets_df["Lat"].apply(lambda x: decimal_to_dms(x, True))
    targets_df["Longitude (DMS)"] = targets_df["Lon"].apply(lambda x: decimal_to_dms(x, False))
    
    # Get auto-label names
    targets_df["Alteration Type"] = targets_df["Cluster"].apply(
        lambda c: cluster_labels[c]["label"] if c in cluster_labels else "Background"
    )
    
    # Assign target IDs: b10a, b10b, b10c, ...
    labels = [f"b10{chr(97+i)}" for i in range(len(targets_df))]
    targets_df.insert(0, "Target ID", labels)
    
    # Add rank
    targets_df.insert(1, "Target Rank", range(1, len(targets_df) + 1))
    
    # Reorder columns for clean output
    coord_cols = ["Target ID", "Target Rank", "Latitude (DMS)", "Longitude (DMS)", "Lat", "Lon"]
    meta_cols = ["Score", "Cluster", "Alteration Type", "Probability"]
    
    # All mineral index columns (everything that's not metadata)
    exclude_cols = set(coord_cols + meta_cols + ["Row", "Column"])
    mineral_cols = [c for c in targets_df.columns if c not in exclude_cols]
    
    final_cols = coord_cols + meta_cols + mineral_cols
    output_df = targets_df[final_cols].copy()
    
    # Save full attribute CSV
    out_path = os.path.join(OUTPUT_FOLDER, "full_attribute_table_copper_targets.csv")
    output_df.to_csv(out_path, index=False)
    
    # Print the full table
    print(f"\nSaved full attribute table to: {out_path}")
    print(f"\nTotal targets: {len(output_df)}")
    print(f"Total attributes per target: {len(mineral_cols)} mineral indices + metadata")
    
    print("\n" + "=" * 100)
    print(f"{'FULL ATTRIBUTE TABLE':^100}")
    print("=" * 100)
    
    pd.set_option('display.max_columns', 50)
    pd.set_option('display.width', 200)
    pd.set_option('display.max_colwidth', 25)
    
    # Print each target vertically for readability
    for _, row in output_df.iterrows():
        print(f"\n{'─' * 60}")
        print(f"  TARGET: {row['Target ID']} (Rank #{row['Target Rank']})")
        print(f"{'─' * 60}")
        print(f"  Location:        {row['Latitude (DMS)']}, {row['Longitude (DMS)']}")
        print(f"  Decimal:         {row['Lat']:.6f}°N, {row['Lon']:.6f}°E")
        print(f"  Score:           {row['Score']:.4f} / 10.0")
        print(f"  Cluster:         {row['Cluster']}")
        print(f"  Alteration Type: {row['Alteration Type']}")
        print(f"  HDBSCAN Prob:    {row['Probability']:.4f}")
        print(f"  {'─' * 40}")
        print(f"  MINERAL INDICES:")
        for col in mineral_cols:
            print(f"    {col:45s}: {row[col]:.6f}")
    
    print("\n" + "=" * 100)
    print("DONE")
    print("=" * 100)

if __name__ == "__main__":
    main()
