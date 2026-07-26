"""
generate_contour_maps.py
========================
Generates publication-quality GIS Contour Maps matching professional geological literature standards.

Outputs:
1. contour_prospectivity_map.png  : Single-page Isoconcentration Contour Map (with contour labels, legend, scalebar, North arrow)
2. contour_multi_panel_grid.png   : 2x2 Multi-Panel Grid showing individual non-overlapping mineral index contours
"""

import os
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.colors import LinearSegmentedColormap
from scipy.interpolate import griddata
import rasterio
import rasterio.warp
from pathlib import Path

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent
HYPERION_FOLDER = Path(r"C:\Users\sujal\Downloads\COPPER_HYPERSPECTRAL\area1")
TIFF_PATTERN = "*_B*_L1GST.TIF"

# Use outputs_bothali if available, else outputs_area1
BOTH_OUT = PROJECT_ROOT / "outputs_bothali"
AREA_OUT = PROJECT_ROOT / "outputs_area1"
OUTPUT_DIR = BOTH_OUT if BOTH_OUT.exists() else AREA_OUT
CSV_DIR = OUTPUT_DIR / "CSV"

def extract_band_number(filename):
    match = re.search(r"_B(\d{3})_", filename)
    return int(match.group(1)) if match else None

def get_spatial_metadata():
    tiff_files = sorted(HYPERION_FOLDER.glob(TIFF_PATTERN))
    for f in tiff_files:
        if extract_band_number(f.name) == 1:
            with rasterio.open(f) as src:
                return src.transform, src.crs
    raise FileNotFoundError("Band 1 TIF file not found.")

def add_north_arrow(ax, x=0.93, y=0.88, size=0.06):
    """Draws a professional GIS North Arrow on the plot."""
    ax.annotate('N', xy=(x, y + size + 0.02), xytext=(x, y),
                xycoords='axes fraction', textcoords='axes fraction',
                ha='center', va='bottom', fontsize=12, fontweight='bold',
                arrowprops=dict(facecolor='black', edgecolor='black', width=2, headwidth=8))

def add_scale_bar(ax, lon_min, lon_max, lat_min, lat_max):
    """Draws a kilometer scale bar in the lower left corner."""
    # Approx 1 deg lat ~ 111 km, 1 deg lon ~ 111 * cos(lat) km
    mid_lat = (lat_min + lat_max) / 2.0
    km_per_deg_lon = 111.0 * np.cos(np.radians(mid_lat))
    
    total_lon_span_km = (lon_max - lon_min) * km_per_deg_lon
    
    # Pick scale bar length: 1 km or 2 km
    scale_km = 1.0 if total_lon_span_km < 3.0 else 2.0
    scale_deg = scale_km / km_per_deg_lon
    
    # Position: 5% from left, 5% from bottom
    x_start = lon_min + (lon_max - lon_min) * 0.06
    y_pos = lat_min + (lat_max - lat_min) * 0.06
    x_end = x_start + scale_deg
    
    ax.plot([x_start, x_end], [y_pos, y_pos], color='black', linewidth=3)
    ax.plot([x_start, x_start], [y_pos, y_pos + (lat_max-lat_min)*0.015], color='black', linewidth=2)
    ax.plot([x_end, x_end], [y_pos, y_pos + (lat_max-lat_min)*0.015], color='black', linewidth=2)
    
    ax.text((x_start + x_end)/2.0, y_pos + (lat_max-lat_min)*0.02, f"{int(scale_km)} km",
            ha='center', va='bottom', fontsize=9, fontweight='bold',
            bbox=dict(boxstyle='square,pad=0.15', facecolor='white', edgecolor='none', alpha=0.7))

def decimal_to_dms_str(val, is_lat=True):
    d = int(abs(val))
    m = int((abs(val) - d) * 60)
    s = int(round(((abs(val) - d) * 60 - m) * 60))
    suffix = ('N' if val >= 0 else 'S') if is_lat else ('E' if val >= 0 else 'W')
    return f"{d}°{m}'{s}\"{suffix}"

def main():
    print("=" * 70)
    print("GENERATING PUBLICATION-QUALITY CONTOUR MAPS")
    print("=" * 70)
    
    # Load data
    minerals_df = pd.read_csv(CSV_DIR / "mineral_indices.csv")
    cluster_df = pd.read_csv(CSV_DIR / "cluster_results.csv")
    pixel_df = pd.read_csv(CSV_DIR / "pixel_locations.csv")
    
    transform, crs = get_spatial_metadata()
    
    r_vals = pixel_df["Row"].values
    c_vals = pixel_df["Column"].values
    xs, ys = rasterio.transform.xy(transform, r_vals, c_vals)
    lons, lats = rasterio.warp.transform(crs, 'EPSG:4326', xs, ys)
    
    df = minerals_df.copy()
    df["Lon"] = lons
    df["Lat"] = lats
    df["Cluster"] = cluster_df["Cluster"].values
    
    # Compute continuous GIS prospectivity score
    sericite = df["Sericite"].values
    gossan = df["Gossan"].values
    clay = df["Clay Minerals"].values
    
    # Normalize 0-10
    norm_s = (sericite - sericite.min()) / (sericite.max() - sericite.min() + 1e-12)
    norm_g = (gossan - gossan.min()) / (gossan.max() - gossan.min() + 1e-12)
    norm_c = (clay - clay.min()) / (clay.max() - clay.min() + 1e-12)
    
    # Composite Score
    score = 2.0 + 8.0 * (0.45 * norm_s + 0.35 * norm_g + 0.20 * norm_c)
    df["Score"] = score
    
    # Create regular grid for interpolation
    grid_size = 250
    lon_min, lon_max = df["Lon"].min(), df["Lon"].max()
    lat_min, lat_max = df["Lat"].min(), df["Lat"].max()
    
    grid_lon = np.linspace(lon_min, lon_max, grid_size)
    grid_lat = np.linspace(lat_min, lat_max, grid_size)
    grid_X, grid_Y = np.meshgrid(grid_lon, grid_lat)
    
    points = np.column_stack((df["Lon"].values, df["Lat"].values))
    
    # Interpolate fields
    grid_score = griddata(points, df["Score"].values, (grid_X, grid_Y), method='cubic')
    grid_sericite = griddata(points, df["Sericite"].values, (grid_X, grid_Y), method='cubic')
    grid_gossan = griddata(points, df["Gossan"].values, (grid_X, grid_Y), method='cubic')
    grid_clay = griddata(points, df["Clay Minerals"].values, (grid_X, grid_Y), method='cubic')
    
    # Get top target points for overlay
    top_targets = df.sort_values(by="Score", ascending=False).head(10)
    
    # --------------------------------------------------------------------------
    # MAP 1: SINGLE CONTOUR MAP (MATCHING USER UPLOADED STYLE)
    # --------------------------------------------------------------------------
    print("\nGenerating Map 1: contour_prospectivity_map.png...")
    
    fig, ax = plt.subplots(figsize=(10, 8), dpi=300)
    
    # Colors: Green (<5.0) -> Yellow (5.0-6.5) -> Pink/Magenta (6.5-8.0) -> Red/Orange (>8.0)
    custom_cmap = LinearSegmentedColormap.from_list("geo_contour", [
        "#8bc34a", # Light Green (<5.0)
        "#ffeb3b", # Bright Yellow (5.0-6.5)
        "#e91e63", # Magenta/Pink (6.5-7.5)
        "#ff5722", # Bright Orange (7.5-8.5)
        "#d50000"  # Deep Red (>8.5)
    ])
    
    levels = np.linspace(np.nanmin(grid_score), np.nanmax(grid_score), 15)
    
    # Filled contours
    cf = ax.contourf(grid_X, grid_Y, grid_score, levels=levels, cmap=custom_cmap, extend='both')
    
    # Isolines with labels
    cs = ax.contour(grid_X, grid_Y, grid_score, levels=levels[::2], colors='purple', linewidths=0.75, alpha=0.8)
    ax.clabel(cs, inline=True, fontsize=7, fmt='%.1f', colors='black')
    
    # Plot Sample/Target Locations (black dots)
    ax.scatter(top_targets["Lon"], top_targets["Lat"], color='black', s=25, zorder=5, label='High Priority Target')
    for idx, r in top_targets.iterrows():
        ax.annotate(f"b10{chr(97 + list(top_targets.index).index(idx))}", (r["Lon"], r["Lat"]),
                    textcoords="offset points", xytext=(5, 5), fontsize=8, fontweight='bold', color='black',
                    bbox=dict(boxstyle='square,pad=0.1', facecolor='white', edgecolor='none', alpha=0.7))
    
    # Styling borders & ticks
    ax.set_title("BOTHALI BLOCK - COPPER PROSPECTIVITY CONTOUR MAP", fontsize=12, fontweight='bold', pad=12)
    ax.set_xlabel("Longitude", fontsize=10, fontweight='bold')
    ax.set_ylabel("Latitude", fontsize=10, fontweight='bold')
    
    # Format axis ticks as DMS
    lon_ticks = np.linspace(lon_min, lon_max, 5)
    lat_ticks = np.linspace(lat_min, lat_max, 5)
    ax.set_xticks(lon_ticks)
    ax.set_yticks(lat_ticks)
    ax.set_xticklabels([decimal_to_dms_str(v, False) for v in lon_ticks], fontsize=8)
    ax.set_yticklabels([decimal_to_dms_str(v, True) for v in lat_ticks], fontsize=8)
    
    # Colorbar Legend
    cbar = fig.colorbar(cf, ax=ax, shrink=0.8, pad=0.03)
    cbar.set_label("Geochemical Prospectivity Score (GIS)", fontsize=9, fontweight='bold')
    
    # Add North Arrow & Scale Bar
    add_north_arrow(ax)
    add_scale_bar(ax, lon_min, lon_max, lat_min, lat_max)
    
    ax.legend(loc='upper left', fontsize=8, framealpha=0.9)
    plt.tight_layout()
    
    out_map1 = OUTPUT_DIR / "contour_prospectivity_map.png"
    plt.savefig(out_map1, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"Saved: {out_map1}")
    
    # --------------------------------------------------------------------------
    # MAP 2: 2x2 MULTI-PANEL CONTOUR GRID (NON-OVERLAPPING COMPARISON)
    # --------------------------------------------------------------------------
    print("\nGenerating Map 2: contour_multi_panel_grid.png...")
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 12), dpi=300)
    
    panels = [
        {"ax": axes[0, 0], "data": grid_sericite, "title": "(a) Sericite Index (Phyllic Core)", "cmap": "YlOrRd", "unit": "Sericite Ratio"},
        {"ax": axes[0, 1], "data": grid_gossan, "title": "(b) Gossan Index (Weathered Sulfide Cap)", "cmap": "Oranges", "unit": "Gossan Ratio"},
        {"ax": axes[1, 0], "data": grid_clay, "title": "(c) Clay Minerals Index (Argillic Zone)", "cmap": "PuBuGn", "unit": "Clay Ratio"},
        {"ax": axes[1, 1], "data": grid_score, "title": "(d) Combined Prospectivity Score", "cmap": custom_cmap, "unit": "Score (0-10)"}
    ]
    
    for p in panels:
        a = p["ax"]
        g_data = p["data"]
        p_levels = np.linspace(np.nanmin(g_data), np.nanmax(g_data), 12)
        
        # Filled Contour
        cf_p = a.contourf(grid_X, grid_Y, g_data, levels=p_levels, cmap=p["cmap"], extend='both')
        
        # Line Contour
        cs_p = a.contour(grid_X, grid_Y, g_data, levels=p_levels[::2], colors='black', linewidths=0.5, alpha=0.7)
        a.clabel(cs_p, inline=True, fontsize=6, fmt='%.2f')
        
        # Scatter target points
        a.scatter(top_targets["Lon"], top_targets["Lat"], color='black', s=15, zorder=5)
        
        # Titles & Labels
        a.set_title(p["title"], fontsize=10, fontweight='bold')
        a.set_xticks(lon_ticks)
        a.set_yticks(lat_ticks)
        a.set_xticklabels([decimal_to_dms_str(v, False) for v in lon_ticks], fontsize=7)
        a.set_yticklabels([decimal_to_dms_str(v, True) for v in lat_ticks], fontsize=7)
        
        # Colorbar
        cb = fig.colorbar(cf_p, ax=a, shrink=0.75, pad=0.02)
        cb.set_label(p["unit"], fontsize=8)
        
        # Add North Arrow & Scale Bar to each
        add_north_arrow(a, x=0.90, y=0.85, size=0.05)
        add_scale_bar(a, lon_min, lon_max, lat_min, lat_max)

    fig.suptitle("BOTHALI BLOCK - MULTI-MINERAL SPECTRAL CONTOUR GRID", fontsize=14, fontweight='bold', y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    
    out_map2 = OUTPUT_DIR / "contour_multi_panel_grid.png"
    plt.savefig(out_map2, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"Saved: {out_map2}")
    
    print("\n" + "=" * 70)
    print("CONTOUR MAP GENERATION COMPLETED SUCCESSFULLY!")
    print(f"1. Single Contour Map : {out_map1}")
    print(f"2. Multi-Panel Grid   : {out_map2}")
    print("=" * 70)

if __name__ == "__main__":
    main()
