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
KML_OUT_PATH = os.path.join(OUTPUT_FOLDER, "quartz_ridges_targets.kml")
KMZ_OUT_PATH = os.path.join(OUTPUT_FOLDER, "quartz_ridges_targets.kmz")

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
    print("IDENTIFYING TOP 50 SILICIFIED QUARTZ RIDGES (GOSSAN-RICH CORES)")
    print("=" * 70)
    
    # 1. Load data
    print("Loading datasets...")
    pixel_df = pd.read_csv(PIXEL_LOC_FILE)
    cluster_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    minerals_df = pd.read_csv(MINERAL_INDICES_FILE)
    
    # Get spatial transform
    transform, crs = get_spatial_metadata()
    
    # Add metadata to minerals
    minerals_df["Cluster"] = cluster_df["Cluster"]
    minerals_df["Probability"] = cluster_df["Probability"]
    minerals_df["Row"] = pixel_df["Row"]
    minerals_df["Column"] = pixel_df["Column"]
    
    # 2. Convert all pixels to coordinates and filter to target KML polygon first
    print("\nFiltering pixels by target KML polygon boundary (Sawti Maam area 1)...")
    from matplotlib.path import Path
    
    polygon_coords = [
        (79.5240698099894, 20.46697492417402),
        (79.54671854977106, 20.46688577347012),
        (79.5441689041966, 20.49016193909931),
        (79.51759544777228, 20.48991880268277),
        (79.5240698099894, 20.46697492417402)
    ]
    poly_path = Path(polygon_coords)
    
    # Vectorized conversion of all pixels to WGS84
    print("Converting all pixels to UTM coordinates...")
    r_vals = minerals_df["Row"].values
    c_vals = minerals_df["Column"].values
    xs, ys = rasterio.transform.xy(transform, r_vals, c_vals)
    
    print("Reprojecting coordinates to WGS84 Lat/Lon...")
    lons, lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
    
    minerals_df["Lon"] = lons
    minerals_df["Lat"] = lats
    
    # Point-in-polygon check
    points = np.column_stack((lons, lats))
    inside_mask = poly_path.contains_points(points)
    
    polygon_df = minerals_df[inside_mask].copy()
    print(f"Pixels inside target polygon: {len(polygon_df):,}")
    
    if len(polygon_df) == 0:
        print("WARNING: No pixels fell inside the polygon boundaries! Exiting.")
        return
        
    # 3. Detect core pixels for quartz mapping WITHIN the polygon
    print("\nDetecting target alteration pixels within the polygon...")
    
    c1_polygon_pixels = polygon_df[polygon_df["Cluster"] == 1]
    c0_polygon_pixels = polygon_df[polygon_df["Cluster"] == 0]
    
    if len(c1_polygon_pixels) > 0:
        print(f"Using Cluster 1 (Advanced Argillic Core) within the polygon: {len(c1_polygon_pixels)} pixels.")
        core_pixels = c1_polygon_pixels
    elif len(c0_polygon_pixels) > 0:
        print(f"Cluster 1 not found inside polygon. Using Cluster 0 (Phyllic Halo) within the polygon: {len(c0_polygon_pixels)} pixels.")
        core_pixels = c0_polygon_pixels
    else:
        print("No alteration clusters found inside polygon. Using all polygon pixels.")
        core_pixels = polygon_df
        
    # Apply Quartz Proxy filter thresholds using the selected core pixels
    gossan_threshold = core_pixels["Gossan"].quantile(0.75)
    clay_threshold = core_pixels["Clay Minerals"].quantile(0.50)
    
    print(f" -> Gossan threshold (75th percentile of core): {gossan_threshold:.3f}")
    print(f" -> Clay Minerals threshold (50th percentile of core): {clay_threshold:.3f}")
    
    print("\nApplying filters to isolate quartz ridge cores...")
    quartz_df = core_pixels[
        (core_pixels["Gossan"] >= gossan_threshold) & 
        (core_pixels["Clay Minerals"] <= clay_threshold) & 
        (core_pixels["NDVI"] < 0.25)
    ].copy()
    
    print(f"Quartz targets passing index filters: {len(quartz_df):,}")
    
    if len(quartz_df) == 0:
        print("WARNING: No quartz candidates matched the thresholds inside the polygon.")
        print("Relaxing thresholds to select best available points inside polygon...")
        quartz_df = core_pixels[(core_pixels["NDVI"] < 0.25)].copy()
        
    # Sort and take top 10
    targets_df = quartz_df.sort_values(by="Gossan", ascending=False).head(10)
    print(f"Selected the Top {len(targets_df)} highest probability quartz targets inside the polygon.")
    
    # 3. Create KML content
    kml_header = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>Top 10 Silicified Quartz Ridges (Filtered)</name>
    <open>1</open>
    <Style id="quartz_style">
      <IconStyle>
        <scale>1.2</scale>
        <Icon>
          <href>http://maps.google.com/mapfiles/kml/paddle/wht-circle.png</href>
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
        
        # Format a clean list for Google Earth description bubble (bypasses Web table stripping bugs)
        html_desc = f"""<![CDATA[
          <div style="font-family: Arial, sans-serif; line-height: 1.5; font-size: 13px;">
            <h3 style="margin-top: 0; color: #424242; font-size: 16px;">Quartz Ridge Target Rank #{count}</h3>
            
            <p style="font-size: 14px; margin: 5px 0;"><b>Classification:</b> <span style="color: #1e88e5; font-weight: bold;">Silicified Quartz Core</span></p>
            <hr style="border: 0; border-top: 1px solid #ddd; margin: 8px 0;" />
            
            <b>Gossan Index:</b> {row['Gossan']:.3f}<br/>
            <b>Clay Minerals:</b> {row['Clay Minerals']:.3f}<br/>
            <b>Sericite Index:</b> {row['Sericite']:.3f}<br/>
            <b>Ferric Oxides:</b> {row['Ferric Oxides']:.3f}<br/>
            <b>Alunite/Kaolinite:</b> {row['Alunite/Kaolinite/Pyrophyllite']:.3f}<br/>
            <b>NDVI (Veg. Index):</b> {row['NDVI']:.3f}<br/>
            
            <hr style="border: 0; border-top: 1px solid #ddd; margin: 8px 0;" />
            <p style="font-size: 11px; color: #666; margin-top: 8px;">This point has been ranked #{count} because it represents a highly silicified quartz-rich core characterized by intense clay depletion and strong gossanous iron-oxide staining.</p>
          </div>
        ]]>"""
        
        placemark = f"""    <Placemark>
      <name>Quartz Target #{count} (Gossan: {row['Gossan']:.3f})</name>
      <styleUrl>#quartz_style</styleUrl>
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
    
    # 4. Write files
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
        
    print(f"\nSaved Quartz Ridges KMZ: {KMZ_OUT_PATH}")
    print("=" * 70)
    print("SUCCESS: Load 'quartz_ridges_targets.kmz' into Google Earth.")
    print("This layer will display WHITE pins representing the Top 10 silicified quartz cores.")
    print("=" * 70)

if __name__ == "__main__":
    main()
