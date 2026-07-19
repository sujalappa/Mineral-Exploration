"""
query_point.py
==============
Extract all mineral index values at a given GPS coordinate (Lat, Lon).
Finds the nearest Hyperion pixel and returns its full attribute table.

Usage:
    python query_point.py <latitude> <longitude>
    python query_point.py 20.4723 79.5386
    
You can also query multiple points by passing a CSV file:
    python query_point.py --csv known_points.csv
    (CSV must have columns: Name, Latitude, Longitude)
"""

import sys
import os
import numpy as np
import pandas as pd
import rasterio
import rasterio.warp
import re

from config import OUTPUT_FOLDER, CSV_FOLDER, HYPERION_FOLDER, TIFF_PATTERN


# ============================================================
# Helpers
# ============================================================

def extract_band_number(filename):
    match = re.search(r"_B(\d{3})_", filename)
    return int(match.group(1)) if match else None


def get_spatial_metadata():
    tiff_files = sorted(HYPERION_FOLDER.glob(TIFF_PATTERN))
    for f in tiff_files:
        if extract_band_number(f.name) == 1:
            with rasterio.open(f) as src:
                return src.transform, src.crs, src.meta
    raise FileNotFoundError("Band 1 not found.")


def decimal_to_dms(dec, is_lat):
    direction = 'N' if is_lat else 'E'
    if dec < 0:
        direction = 'S' if is_lat else 'W'
        dec = abs(dec)
    degrees = int(dec)
    minutes = int((dec - degrees) * 60)
    seconds = round((dec - degrees - minutes / 60) * 3600, 2)
    return f"{degrees} deg {minutes}'{seconds}\"{direction}"


# ============================================================
# Core: Query a single point
# ============================================================

def query_single_point(lat, lon, minerals_df, cluster_df, pixel_df, 
                       all_lats, all_lons, cluster_labels=None):
    """
    Find the nearest pixel to the given lat/lon and return its attributes.
    """
    # Find nearest pixel by Euclidean distance in lat/lon space
    distances = np.sqrt((all_lats - lat)**2 + (all_lons - lon)**2)
    nearest_idx = np.argmin(distances)
    min_dist = distances[nearest_idx]
    
    # Distance in approximate meters (1 degree ~ 111km)
    dist_meters = min_dist * 111000
    
    # Get all mineral values at this pixel
    mineral_values = minerals_df.iloc[nearest_idx].to_dict()
    cluster = int(cluster_df.iloc[nearest_idx]["Cluster"])
    probability = float(cluster_df.iloc[nearest_idx]["Probability"])
    pixel_lat = all_lats[nearest_idx]
    pixel_lon = all_lons[nearest_idx]
    
    # Get alteration label if auto-labeler results available
    alt_label = "Noise / Background"
    if cluster_labels and cluster in cluster_labels:
        alt_label = cluster_labels[cluster]["label"]
    elif cluster == -1:
        alt_label = "Noise (unclassified)"
    
    return {
        "pixel_lat": pixel_lat,
        "pixel_lon": pixel_lon,
        "distance_m": dist_meters,
        "cluster": cluster,
        "alt_label": alt_label,
        "probability": probability,
        "minerals": mineral_values
    }


# ============================================================
# Main
# ============================================================

def main():
    print("=" * 60)
    print("MINERAL INDEX POINT QUERY TOOL")
    print("=" * 60)
    
    # Parse arguments
    if len(sys.argv) < 3 and "--csv" not in sys.argv:
        print("\nUsage:")
        print("  python query_point.py <lat> <lon>")
        print("  python query_point.py <lat> <lon> <name>")
        print("  python query_point.py --csv <file.csv>")
        print("\nExample:")
        print("  python query_point.py 20.4723 79.5386")
        print("  python query_point.py 20.4723 79.5386 \"Known Cu Site\"")
        sys.exit(1)
    
    # Load data
    print("\nLoading datasets...")
    minerals_df = pd.read_csv(os.path.join(CSV_FOLDER, "mineral_indices.csv"))
    cluster_df = pd.read_csv(os.path.join(CSV_FOLDER, "cluster_results.csv"))
    pixel_df = pd.read_csv(os.path.join(CSV_FOLDER, "pixel_locations.csv"))
    
    transform, crs, meta = get_spatial_metadata()
    
    # Pre-compute lat/lon for all pixels
    print("Computing coordinates for all pixels...")
    r_vals = pixel_df["Row"].values
    c_vals = pixel_df["Column"].values
    xs, ys = rasterio.transform.xy(transform, r_vals, c_vals)
    all_lons, all_lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
    all_lats = np.array(all_lats)
    all_lons = np.array(all_lons)
    
    # Load auto-labeler
    try:
        from auto_labeler import auto_label_clusters
        cluster_labels = auto_label_clusters()
    except Exception:
        cluster_labels = None
    
    # Determine query mode
    if "--csv" in sys.argv:
        csv_idx = sys.argv.index("--csv")
        csv_path = sys.argv[csv_idx + 1]
        points_df = pd.read_csv(csv_path)
        queries = []
        for _, row in points_df.iterrows():
            queries.append((row["Latitude"], row["Longitude"], str(row.get("Name", ""))))
    else:
        lat = float(sys.argv[1])
        lon = float(sys.argv[2])
        name = sys.argv[3] if len(sys.argv) > 3 else "Query Point"
        queries = [(lat, lon, name)]
    
    # Run queries
    results = []
    
    for lat, lon, name in queries:
        result = query_single_point(
            lat, lon, minerals_df, cluster_df, pixel_df,
            all_lats, all_lons, cluster_labels
        )
        
        print(f"\n{'=' * 60}")
        print(f"  QUERY: {name}")
        print(f"  Input:  {lat:.6f} N, {lon:.6f} E")
        print(f"  Nearest Pixel: {result['pixel_lat']:.6f} N, {result['pixel_lon']:.6f} E")
        print(f"  Distance to nearest pixel: {result['distance_m']:.1f} m")
        
        if result['distance_m'] > 100:
            print(f"  ** WARNING: Nearest pixel is {result['distance_m']:.0f}m away! **")
        
        print(f"  Cluster: {result['cluster']} ({result['alt_label']})")
        print(f"  HDBSCAN Probability: {result['probability']:.4f}")
        print(f"  {'_' * 45}")
        print(f"  MINERAL INDICES:")
        
        for idx_name, val in result['minerals'].items():
            print(f"    {idx_name:42s} : {val:.6f}")
        
        # Store for CSV output
        row_data = {
            "Name": name,
            "Input Lat": lat,
            "Input Lon": lon,
            "Pixel Lat": result['pixel_lat'],
            "Pixel Lon": result['pixel_lon'],
            "Distance (m)": round(result['distance_m'], 1),
            "Cluster": result['cluster'],
            "Alteration Type": result['alt_label'],
            "Probability": result['probability'],
        }
        row_data.update(result['minerals'])
        results.append(row_data)
    
    # Save results
    results_df = pd.DataFrame(results)
    out_path = os.path.join(OUTPUT_FOLDER, "queried_points_attributes.csv")
    results_df.to_csv(out_path, index=False)
    
    print(f"\n{'=' * 60}")
    print(f"Results saved to: {out_path}")
    print(f"Total points queried: {len(results)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
