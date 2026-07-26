from pathlib import Path
import os

# ==========================================================
# PROJECT ROOT
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parent

# ==========================================================
# HYPERION TIFF DIRECTORY
# ==========================================================

HYPERION_FOLDER = Path(
    r"C:\Users\sujal\Downloads\COPPER_HYPERSPECTRAL\area1"
)

# ==========================================================
# INDEX CSV
# ==========================================================

INDEX_CSV = PROJECT_ROOT / "data" / "hyperion_indices.csv"

# ==========================================================
# OUTPUT DIRECTORIES
# ==========================================================

OUTPUT_FOLDER = PROJECT_ROOT / "outputs_area1_validation"

GEOTIFF_FOLDER = OUTPUT_FOLDER / "GeoTIFFs"

CSV_FOLDER = OUTPUT_FOLDER / "CSV"

LOG_FOLDER = OUTPUT_FOLDER / "Logs"

PARQUET_FOLDER = OUTPUT_FOLDER / "PARQUET"
# Automatically create folders

MODEL_FOLDER = OUTPUT_FOLDER / "MODELS"

MODEL_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)

for folder in [
    OUTPUT_FOLDER,
    GEOTIFF_FOLDER,
    CSV_FOLDER,
    LOG_FOLDER,
    PARQUET_FOLDER
]:
    folder.mkdir(parents=True, exist_ok=True)

# ==========================================================
# DATA SETTINGS
# ==========================================================

NODATA_VALUE = -9999.0

SAVI_L = 0.5

EPS = 1e-12

# ==========================================================
# TIFF SEARCH PATTERN
# ==========================================================

TIFF_PATTERN = "*_B*_L1GST.TIF"

EXPECTED_BANDS = 242

# ==========================================================
# AUTO-DETECT KML/KMZ BOUNDARY POLYGON
# ==========================================================

def load_polygon_from_kml_or_kmz():
    import glob
    import zipfile
    import re
    
    # Search paths: Project Root, Project Root/data, and Hyperion Folder
    search_dirs = [PROJECT_ROOT, PROJECT_ROOT / "data", HYPERION_FOLDER]
    
    for directory in search_dirs:
        if not os.path.exists(directory):
            continue
        # Find .kmz or .kml files
        files = glob.glob(os.path.join(directory, "*.kmz")) + glob.glob(os.path.join(directory, "*.kml"))
        # Exclude our output targets
        files = [f for f in files if "interactive" not in f and "quartz" not in f and "clustering" not in f]
        
        if files:
            target_file = files[0]
            xml_content = None
            try:
                if target_file.endswith(".kmz"):
                    with zipfile.ZipFile(target_file, 'r') as zip_ref:
                        for name in zip_ref.namelist():
                            if name.endswith(".kml"):
                                xml_content = zip_ref.read(name).decode("utf-8")
                                break
                else:
                    with open(target_file, "r", encoding="utf-8", errors="ignore") as f:
                        xml_content = f.read()
                        
                if xml_content:
                    coords_match = re.search(r"<coordinates>(.*?)</coordinates>", xml_content, re.DOTALL)
                    if coords_match:
                        coords_str = coords_match.group(1).strip()
                        points = []
                        for chunk in coords_str.split():
                            parts = chunk.split(",")
                            if len(parts) >= 2:
                                points.append((float(parts[0]), float(parts[1])))
                        if len(points) >= 3:
                            print(f"\n[AUTO-DETECT] Loaded boundary polygon from: {os.path.basename(target_file)} ({len(points)} coordinates)")
                            return points
            except Exception as e:
                print(f"Error reading KML/KMZ: {e}")
                
    # Fallback default coordinates (Sawti Maam Area 1)
    return [
        (79.5240698099894, 20.46697492417402),
        (79.54671854977106, 20.46688577347012),
        (79.5441689041966, 20.49016193909931),
        (79.51759544777228, 20.48991880268277),
        (79.5240698099894, 20.46697492417402)
    ]

POLYGON_COORDS = load_polygon_from_kml_or_kmz()

if __name__ == "__main__":

    print("=" * 60)

    print("Hyperion Folder")
    print(HYPERION_FOLDER)

    print()

    print("Formula CSV")
    print(INDEX_CSV)

    print()

    print("Output Folder")
    print(OUTPUT_FOLDER)

    print()

    print("Expected Bands :", EXPECTED_BANDS)

    print("NoData :", NODATA_VALUE)

    print("EPS :", EPS)

    print("=" * 60)