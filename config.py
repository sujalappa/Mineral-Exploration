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

OUTPUT_FOLDER = PROJECT_ROOT / "outputs_specific_area_1"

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
# DEBUG
# ==========================================================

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