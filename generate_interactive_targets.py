import os
import re
import pandas as pd
import numpy as np
import rasterio
import rasterio.warp
import zipfile

# ==========================================================
# PATHS & CONFIG
# ==========================================================
from config import (
    OUTPUT_FOLDER, 
    CSV_FOLDER, 
    HYPERION_FOLDER,
    TIFF_PATTERN,
    POLYGON_COORDS
)

PIXEL_LOC_FILE = os.path.join(CSV_FOLDER, "pixel_locations.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")
MINERAL_INDICES_FILE = os.path.join(CSV_FOLDER, "mineral_indices.csv")
KML_OUT_PATH = os.path.join(OUTPUT_FOLDER, "interactive_high_priority_targets.kml")
KMZ_OUT_PATH = os.path.join(OUTPUT_FOLDER, "interactive_high_priority_targets.kmz")

def decimal_to_dms(deg, is_lat):
    direction = ""
    if is_lat:
        direction = "N" if deg >= 0 else "S"
    else:
        direction = "E" if deg >= 0 else "W"
    
    deg = abs(deg)
    d = int(deg)
    m_float = (deg - d) * 60
    m = int(m_float)
    s = round((m_float - m) * 60, 2)
    
    if s >= 60.0:
        s = 0.0
        m += 1
    if m >= 60:
        m = 0
        d += 1
        
    return f"{d}°{m}'{s:.2f}\"{direction}"

def extract_band_number(filename):
    match = re.search(r"_B(\d{3})_", filename)
    return int(match.group(1)) if match else None

def get_spatial_metadata():
    tiff_files = sorted(HYPERION_FOLDER.glob(TIFF_PATTERN))
    first_file = None
    for f in tiff_files:
        if extract_band_number(f.name) == 1:
            first_file = f
            break
    if first_file is None:
        raise FileNotFoundError("Raw Band 1 TIF not found to extract spatial metadata.")
    
    with rasterio.open(first_file) as src:
        transform = src.transform
        crs = src.crs
    return transform, crs

def main():
    print("=" * 70)
    print("GENERATING TOP 50 CLICKABLE TARGETS (GEOCHEMICALLY GRADED)")
    print("=" * 70)
    
    # 1. Load data
    print("Loading data files...")
    pixel_df = pd.read_csv(PIXEL_LOC_FILE)
    cluster_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    minerals_df = pd.read_csv(MINERAL_INDICES_FILE)
    
    # Get spatial transform
    transform, crs = get_spatial_metadata()
    
    # 2. Compute Geochemically Graded Prospectivity Score (Dynamic via Auto-Labeler)
    from auto_labeler import auto_label_clusters, print_classification
    
    cluster_labels = auto_label_clusters()
    print_classification(cluster_labels)
    
    print("\nCalculating continuous Geochemical Intensity Scores (GIS)...")
    
    clusters = cluster_df["Cluster"].values
    probs = cluster_df["Probability"].values
    
    # Initialize scores
    scores = np.ones(len(clusters), dtype=np.float32)  # Default background = 1.0
    
    # Pre-compute grading values and normalization ranges for each labeled cluster
    cluster_grading = {}
    for cid, info in cluster_labels.items():
        # Sum the grading indices for this cluster type
        grading_vals = np.zeros(len(clusters), dtype=np.float32)
        for idx_name in info["grading_indices"]:
            if idx_name in minerals_df.columns:
                grading_vals += minerals_df[idx_name].values
        
        # Compute min/max for normalization across ALL pixels
        g_min = np.min(grading_vals)
        g_max = np.max(grading_vals)
        g_max = g_max if g_max > g_min else g_min + 1e-12
        
        cluster_grading[cid] = {
            "vals": grading_vals,
            "min": g_min,
            "max": g_max,
            "base": info["base_score"],
            "range": info["score_range"]
        }
    
    # Compute graded scores dynamically
    for idx, c in enumerate(clusters):
        if c in cluster_grading:
            g = cluster_grading[c]
            norm_val = (g["vals"][idx] - g["min"]) / (g["max"] - g["min"])
            scores[idx] = g["base"] + g["range"] * norm_val
        else:
            scores[idx] = 1.0
            
    # Add scores and metadata to mineral dataframe
    minerals_df["Score"] = scores
    minerals_df["Cluster"] = clusters
    minerals_df["Probability"] = probs
    minerals_df["Row"] = pixel_df["Row"]
    minerals_df["Column"] = pixel_df["Column"]
    
    # 3. Filter for points inside the user-specified polygon (Sawti Maam area 1)
    print("\nFiltering pixels by target KML polygon boundary (Sawti Maam area 1)...")
    from matplotlib.path import Path
    
    poly_path = Path(POLYGON_COORDS)
    
    # Filter minerals_df to include all valid alteration clusters (exclude noise -1)
    candidates_df = minerals_df[minerals_df["Cluster"] != -1].copy()
    print(f"Candidates in clusters: {len(candidates_df):,}")
    
    if len(candidates_df) == 0:
        print("No alteration pixels found. Exiting.")
        return
        
    # Convert all candidate pixels to UTM x, y in a vectorized way
    print("Converting candidate pixels to UTM coordinates...")
    r_vals = candidates_df["Row"].values
    c_vals = candidates_df["Column"].values
    xs, ys = rasterio.transform.xy(transform, r_vals, c_vals)
    
    # Vectorized UTM to WGS84 conversion
    print("Reprojecting UTM coordinates to WGS84 Lat/Lon...")
    lons, lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
    
    candidates_df["Lon"] = lons
    candidates_df["Lat"] = lats
    
    # Perform point-in-polygon check
    print("Filtering points inside target polygon...")
    points = np.column_stack((lons, lats))
    inside_mask = poly_path.contains_points(points)
    
    filtered_df = candidates_df[inside_mask].copy()
    print(f"Pixels inside target polygon: {len(filtered_df):,}")
    
    if len(filtered_df) == 0:
        print("WARNING: No target pixels fell inside the polygon boundaries!")
        print("Selecting top pixels globally as fallback.")
        filtered_df = candidates_df
        
    # Sort globally by Score and take Top 10
    targets_df = filtered_df.sort_values(by="Score", ascending=False).head(10)
    print(f"Selected the Top {len(targets_df)} high-priority targets inside the polygon.")
    
    # 4. Create KML content
    kml_header = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>Top 10 Clickable Copper Targets (Filtered)</name>
    <open>1</open>
    <Style id="target_style">
      <IconStyle>
        <scale>1.2</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/red-circle.png</href>
        </Icon>
        <hotSpot x="32" y="1" xunits="pixels" yunits="pixels"/>
      </IconStyle>
    </Style>
"""
    
    kml_placemarks = []
    
    print("\nBuilding pins for Google Earth...")
    
    count = 1
    for _, row in targets_df.iterrows():
        lon, lat = row["Lon"], row["Lat"]
        
        # Get coordinates in UTM for info bubble
        x, y = rasterio.transform.xy(transform, int(row["Row"]), int(row["Column"]))
        
        cluster_name = "Advanced Argillic Core" if row["Cluster"] == 1 else "Phyllic Alteration Halo" if row["Cluster"] == 0 else "Background"
        
        # Format a clean list for Google Earth description bubble (bypasses Web table stripping bugs)
        html_desc = f"""<![CDATA[
          <div style="font-family: Arial, sans-serif; line-height: 1.5; font-size: 13px;">
            <h3 style="margin-top: 0; color: #d32f2f; font-size: 16px;">Top Target Rank #{count}</h3>
            
            <p style="font-size: 14px; margin: 5px 0;"><b>Prospectivity Score:</b> <span style="color: #d32f2f; font-weight: bold;">{row['Score']:.2f} / 10.0</span></p>
            <hr style="border: 0; border-top: 1px solid #ddd; margin: 8px 0;" />
            
            <b>Alteration Type:</b> {cluster_name}<br/>
            <b>Sericite Index:</b> {row['Sericite']:.3f}<br/>
            <b>Clay Minerals:</b> {row['Clay Minerals']:.3f}<br/>
            <b>Gossan Index:</b> {row['Gossan']:.3f}<br/>
            <b>Ferric Oxides:</b> {row['Ferric Oxides']:.3f}<br/>
            <b>Carbonates/Chlorite:</b> {row['Carbonate/Chlorite/Epidote']:.3f}<br/>
            <b>NDVI (Veg. Index):</b> {row['NDVI']:.3f}<br/>
            
            <hr style="border: 0; border-top: 1px solid #ddd; margin: 8px 0;" />
            <p style="font-size: 11px; color: #666; margin-top: 8px;">This point has been ranked #{count} in prospectivity because it represents the highest concentration of alteration minerals inside your target region.</p>
          </div>
        ]]>"""
        
        placemark = f"""    <Placemark>
      <name>Target #{count} (Score: {row['Score']:.2f})</name>
      <styleUrl>#target_style</styleUrl>
      <description>{html_desc}</description>
      <Point>
        <coordinates>{lon:.6f},{lat:.6f},0</coordinates>
      </Point>
    </Placemark>"""
        kml_placemarks.append(placemark)
        count += 1
        
    kml_footer = """  </Document>
</kml>
"""
    
    # 5. Write files
    kml_content = kml_header + "\n".join(kml_placemarks) + kml_footer
    
    with open(KML_OUT_PATH, "w") as f:
        f.write(kml_content)
    print(f"Temporary KML written to: {KML_OUT_PATH}")
    
    # Package into KMZ
    print("Packaging KML into KMZ file...")
    with zipfile.ZipFile(KMZ_OUT_PATH, 'w', zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(KML_OUT_PATH, arcname=os.path.basename(KML_OUT_PATH))
        
    # Clean up temporary KML file
    if os.path.exists(KML_OUT_PATH):
        os.remove(KML_OUT_PATH)
        
    print(f"\nSaved Graded Top 10 KMZ: {KMZ_OUT_PATH}")
    
    # Save targets to CSV
    csv_out_path = os.path.join(OUTPUT_FOLDER, "top_10_copper_targets.csv")
    export_df = targets_df.copy()
    export_df = export_df.reset_index(drop=True)
    export_df.index = export_df.index + 1
    export_df.index.name = "Target Rank"
    
    # Calculate DMS format coordinates
    export_df["Latitude (DMS)"] = export_df["Lat"].apply(lambda x: decimal_to_dms(x, is_lat=True))
    export_df["Longitude (DMS)"] = export_df["Lon"].apply(lambda x: decimal_to_dms(x, is_lat=False))
    export_df = export_df.rename(columns={"Lat": "Latitude (Decimal)", "Lon": "Longitude (Decimal)"})
    
    columns_to_save = [
        "Score", "Cluster", "Probability", 
        "Latitude (DMS)", "Longitude (DMS)", "Latitude (Decimal)", "Longitude (Decimal)",
        "Sericite", "Clay Minerals", "Gossan", "Ferric Oxides",
        "Carbonate/Chlorite/Epidote", "Alunite/Kaolinite/Pyrophyllite", "NDVI"
    ]
    columns_to_save = [c for c in columns_to_save if c in export_df.columns]
    export_df = export_df[columns_to_save]
    
    export_df.to_csv(csv_out_path)
    print(f"Saved Top 10 Copper Targets CSV to: {csv_out_path}")
    print("=" * 70)
    print("SUCCESS: Load 'interactive_high_priority_targets.kmz' into Google Earth.")
    print("This layer will display the Top 10 most geochemically intense alteration targets.")
    print("=" * 70)

if __name__ == "__main__":
    main()
