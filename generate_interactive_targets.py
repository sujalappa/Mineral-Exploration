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
    TIFF_PATTERN
)

PIXEL_LOC_FILE = os.path.join(CSV_FOLDER, "pixel_locations.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")
MINERAL_INDICES_FILE = os.path.join(CSV_FOLDER, "mineral_indices.csv")
KML_OUT_PATH = os.path.join(OUTPUT_FOLDER, "interactive_high_priority_targets.kml")
KMZ_OUT_PATH = os.path.join(OUTPUT_FOLDER, "interactive_high_priority_targets.kmz")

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
    
    # 2. Compute Geochemically Graded Prospectivity Score
    print("\nCalculating continuous Geochemical Intensity Scores (GIS)...")
    
    # Extract values
    sericite = minerals_df["Sericite"].values
    clay = minerals_df["Clay Minerals"].values
    gossan = minerals_df["Gossan"].values
    chlorite = minerals_df["Carbonate/Chlorite/Epidote"].values
    epidote = minerals_df["Epidote/Chlorite/Amphibole"].values
    ndvi = minerals_df["NDVI"].values
    
    clusters = cluster_df["Cluster"].values
    probs = cluster_df["Probability"].values
    
    # Calculate raw geochemical intensity for each zone
    # For Cluster 1 (Advanced Argillic Core): We want high Alunite/Kaolinite + Alteration + 5*Gossan
    alunite = minerals_df["Alunite/Kaolinite/Pyrophyllite"].values
    alteration = minerals_df["Alteration"].values
    gossan = minerals_df["Gossan"].values
    c1_gis = alunite + alteration + (5.0 * gossan)
    
    # For Cluster 0 (Phyllic Halo): We want high Sericite + 2*Clay + 5*Gossan
    sericite = minerals_df["Sericite"].values
    clay = minerals_df["Clay Minerals"].values
    c0_gis = sericite + (2.0 * clay) + (5.0 * gossan)
    c0_mask = clusters == 0
    c1_mask = clusters == 1
    
    if np.any(c0_mask):
        c0_min = np.min(c0_gis[c0_mask])
        c0_max = np.max(c0_gis[c0_mask])
    else:
        c0_min, c0_max = 0.0, 1.0
        
    c0_max = c0_max if c0_max > c0_min else c0_min + 1.0
        
    if np.any(c1_mask):
        c1_min = np.min(c1_gis[c1_mask])
        c1_max = np.max(c1_gis[c1_mask])
    else:
        c1_min, c1_max = 0.0, 1.0
        
    c1_max = c1_max if c1_max > c1_min else c1_min + 1.0
    # Initialize scores
    scores = np.ones(len(clusters), dtype=np.float32) # Default background = 1.0
    
    # Compute graded scores
    for idx, c in enumerate(clusters):
        if c == 1:
            # Graded score between 5.0 and 10.0 based on actual mineral intensity in the core
            norm_val = (c1_gis[idx] - c1_min) / (c1_max - c1_min + 1e-12)
            scores[idx] = 5.0 + 5.0 * norm_val
        elif c == 0:
            # Graded score between 2.0 and 8.0 based on alteration intensity in the halo
            norm_val = (c0_gis[idx] - c0_min) / (c0_max - c0_min + 1e-12)
            scores[idx] = 2.0 + 6.0 * norm_val
            
    # Add scores and metadata to mineral dataframe
    minerals_df["Score"] = scores
    minerals_df["Cluster"] = clusters
    minerals_df["Probability"] = probs
    minerals_df["Row"] = pixel_df["Row"]
    minerals_df["Column"] = pixel_df["Column"]
    
    # 3. Filter for points inside the user-specified polygon (Sawti Maam area 1)
    print("\nFiltering pixels by target KML polygon boundary (Sawti Maam area 1)...")
    from matplotlib.path import Path
    
    # Define polygon coordinates provided by the user
    polygon_coords = [
        (79.5240698099894, 20.46697492417402),
        (79.54671854977106, 20.46688577347012),
        (79.5441689041966, 20.49016193909931),
        (79.51759544777228, 20.48991880268277),
        (79.5240698099894, 20.46697492417402)
    ]
    poly_path = Path(polygon_coords)
    
    # Filter minerals_df to only include clusters 0 and 1
    candidates_df = minerals_df[minerals_df["Cluster"].isin([0, 1])].copy()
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
    print("=" * 70)
    print("SUCCESS: Load 'interactive_high_priority_targets.kmz' into Google Earth.")
    print("This layer will display the Top 10 most geochemically intense alteration targets.")
    print("=" * 70)

if __name__ == "__main__":
    main()
