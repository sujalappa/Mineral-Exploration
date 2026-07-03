# Hyperion Hyperspectral Mineral Exploration Pipeline

This repository contains a complete, automated end-to-end hyperspectral remote sensing and machine learning pipeline for mineral exploration. It is specifically designed to process **EO-1 Hyperion spaceborne hyperspectral data** to locate hydrothermal alteration mineral zones (such as copper-bearing porphyry indicators, phyllic halos, and silicified quartz ridges).

---

## 🌋 Geological & Scientific Overview

### 1. Hydrothermal Alteration Zoning
Porphyry copper and epithermal gold deposits form distinct geochemical alteration envelopes due to hot, mineral-rich fluids reacting with the host rock:
* **Advanced Argillic Core (High Prospectivity):** Dominated by **Alunite, Kaolinite, and Pyrophyllite**. This zone is heavily depleted in carbonates and chlorites.
* **Phyllic Halo (Medium-High Prospectivity):** Dominated by **Sericite (Muscovite/Illite)** and **Clay Minerals**, often heavily oxidized at the surface to form **Gossans** (weathered iron caps rich in Ferric Oxides).
* **Propylitic Outer Zone:** Dominated by **Chlorite, Epidote, and Carbonates (Calcite/Dolomite)**.

### 2. Spectral Index Physics
Spaceborne spectrometers capture the reflectance signatures of minerals based on their molecular chemistry:
* **Al-OH absorption ($2.16 - 2.20\ \mu\text{m}$):** Diagnostic for Alunite, Kaolinite, and Sericite.
* **Fe,Mg-OH and $CO_3$ absorption ($2.30 - 2.35\ \mu\text{m}$):** Diagnostic for Chlorite, Epidote, and Carbonate minerals.
* **Iron Oxides absorption ($0.40 - 0.90\ \mu\text{m}$):** Diagnostic for Ferric Iron ($Fe^{3+}$) and Gossan formations.

Our pipeline calculates **19 separate spectral indices** using relative absorption band depths and band ratios to map these features.

---

## 🛠️ Pipeline Architecture

The pipeline consists of modular Python scripts executed in sequence:

```mermaid
graph TD
    A[Raw Hyperion L1GST TIFFs] --> B[hyperion_loader.py]
    B -->|Gain Scaling & Polygon Masking| C[index_calculator.py]
    C -->|Calculates 19 Indices| D[feature_preprocessing.py]
    D -->|Z-Score Normalization| E[feature_selection.py]
    E -->|Correlation Thresholding| F[hdbscan_clustering.py]
    F -->|Direct HDBSCAN Clustering| G[interpret_clusters.py]
    G -->|Extracts Cluster Signatures| H[Exporter Scripts]
    H --> I[generate_outputs.py]
    H --> J[generate_interactive_targets.py]
    H --> K[generate_quartz_map.py]
```

### Script Directory

1. **`config.py`**: Centralized project configuration. Stores file paths, Hyperion spectral band mapping, outputs directories, and target KML boundary coordinates.
2. **`hyperion_loader.py`**: Loads raw sensor bands, applies Point-in-Polygon filtering to mask data to coordinates at load time, and scales Digital Numbers (DN) to true physical radiance values (divides VNIR by 40, SWIR by 80).
3. **`index_calculator.py`**: Evaluates formulas to calculate 19 geochemical indices (e.g., Alteration, Sericite, Alunite, Clay Minerals, Carbonates, NDVI, SAVI) for all target pixels.
4. **`feature_preprocessing.py`**: Cleans data and standardizes the calculated indices to Z-scores.
5. **`feature_selection.py`**: Performs dynamic correlation analysis. If two index features are highly correlated (e.g., Muscovite and Sericite), it prunes one to prevent multi-collinearity during clustering.
6. **`hdbscan_clustering.py`**: Runs **direct HDBSCAN** (Hierarchical Density-Based Spatial Clustering of Applications with Noise) on 100% of the target pixels to isolate geochemically distinct mineral zones.
7. **`interpret_clusters.py`**: Computes the median values of each spectral index for each cluster, outputting a geological signature table.
8. **`generate_outputs.py`**: Reconstructs the spatial grid and saves georeferenced GeoTIFF map overlays and Google Earth KMZ map layers.
9. **`generate_interactive_targets.py`**: Scores pixels using a continuous **Geochemical Intensity Score (GIS)** and exports the **Top 10 highest priority Copper Targets** as interactive red pins.
10. **`generate_quartz_map.py`**: Applies strict kaolinite/clay depletion and gossan-staining thresholds to locate the **Top 10 Silicified Quartz Ridges** as white pins.

---

## 🚀 How to Run the Pipeline

Run the scripts in order from your terminal:

```bash
# Step 1: Load raw data, apply polygon mask, and calculate mineral indices
python index_calculator.py

# Step 2: Standardize the features
python feature_preprocessing.py

# Step 3: Perform dynamic feature selection (correlation filtering)
python feature_selection.py

# Step 4: Run HDBSCAN clustering on the polygon data
python hdbscan_clustering.py

# Step 5: Compute median spectral signatures for clusters
python interpret_clusters.py

# Step 6: Generate georeferenced GeoTIFFs and map overlays
python generate_outputs.py

# Step 7: Export Top 10 geochemically graded copper targets (Red Pins)
python generate_interactive_targets.py

# Step 8: Export Top 10 silicified quartz ridge targets (White Pins)
python generate_quartz_map.py
```

---

## 🧭 Boundary Auto-Detection (KML/KMZ)

The pipeline dynamically extracts targeting boundaries from your GIS vector data:
* **No Manual Coordinates Editing:** You do not need to copy-paste latitude/longitude coordinates into the code.
* **Auto-Discovery:** At runtime, the script scans your project root directory and `data/` subdirectory for any `.kml` or `.kmz` files (excluding output target files).
* **Automatic Crop:** It parses the XML data, extracts the boundary coordinates, and immediately masks/crops your raw hyperspectral TIFF image to the target boundary during the load phase.
* **Fallback:** If no KML/KMZ files are detected, the pipeline automatically falls back to the default Sawti Maam Area 1 coordinates.

---

## 📂 Output Folder Structure

All pipeline runs write outputs to **`outputs_specific_area_1/`**:

* **`CSV/`**: 
  * `mineral_indices.csv`: Computed indices per pixel.
  * `pixel_locations.csv`: Map row/column spatial coordinates.
  * `cluster_results.csv`: Cluster ID assignment and probability scores per pixel.
* **`PARQUET/`**: 
  * Parquet formats of processed features for fast reading/writing.
* **`GeoTIFFs/`**: 
  * Gridded spatial TIFF maps of alteration zones and indices.
* **`KML/` / `.kmz` files at the folder root**:
  * `alteration_clustering_map.kmz`: Spatial overlay of the clustering zones.
  * `interactive_high_priority_targets.kmz`: Top 10 Copper Targets (Red circle pins).
  * `quartz_ridges_targets.kmz`: Top 10 Silicified Quartz Cores (White circle pins).

---

## 🗺️ Google Earth Compatibility

### Bypassing Table-Stripping in Google Earth Web
Newer versions of Google Earth (Web & Mobile, v10+) apply a strict HTML sanitizer that strips `<table>` elements from KML descriptions, rendering them as raw text labeled `TABLE SECTION`. 

To prevent this, our exporter scripts format pin descriptions into a clean, bulleted vertical list using bold (`<b>`) and line break (`<br/>`) tags. This renders beautifully as native text on all Google Earth clients:

* **Top Target Rank #1**
* **Prospectivity Score:** `10.00 / 10.0`
* **Alteration Type:** `Advanced Argillic Core`
* **Sericite Index:** `1.579`
* **Clay Minerals:** `0.587`
* **Gossan Index:** `0.311`
* **Latitude/Longitude**
