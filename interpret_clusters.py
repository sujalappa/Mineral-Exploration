import os
import pandas as pd
import numpy as np

from config import OUTPUT_FOLDER, CSV_FOLDER

MINERAL_INDICES_FILE = os.path.join(CSV_FOLDER, "mineral_indices.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")
SIGNATURES_OUT_FILE = os.path.join(OUTPUT_FOLDER, "cluster_signatures.csv")

def main():
    print("=" * 70)
    print("ANALYZING GEOLOGICAL CLUSTER SIGNATURES")
    print("=" * 70)
    
    # 1. Load data
    print("Loading data files...")
    if not os.path.exists(MINERAL_INDICES_FILE) or not os.path.exists(CLUSTER_RESULTS_FILE):
        raise FileNotFoundError("Could not find mineral_indices.csv or cluster_results.csv. Make sure the previous steps ran successfully.")
        
    indices_df = pd.read_csv(MINERAL_INDICES_FILE)
    clusters_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    
    # 2. Merge dataframes
    print("Merging features with cluster labels...")
    merged_df = pd.concat([clusters_df["Cluster"], indices_df], axis=1)
    
    # 3. Calculate median signatures for each cluster
    print("Calculating median index values per cluster...")
    # Group by cluster and compute median
    signatures = merged_df.groupby("Cluster").median()
    
    # Count pixels per cluster
    pixel_counts = merged_df["Cluster"].value_counts().sort_index()
    signatures.insert(0, "PixelCount", pixel_counts)
    
    # Calculate percentage
    total_pixels = len(merged_df)
    signatures.insert(1, "Percentage", (pixel_counts / total_pixels * 100).round(2))
    
    # Save signature analysis to CSV
    signatures.to_csv(SIGNATURES_OUT_FILE)
    print(f"Signatures saved to: {SIGNATURES_OUT_FILE}")
    
    # 4. Display signatures in a clean format
    print("\n" + "=" * 80)
    print(f"{'INDEX SIGNATURES (MEDIAN VALUES)':^80}")
    print("=" * 80)
    
    # Transpose for easier vertical scrolling in terminal
    transposed = signatures.T
    pd.set_option('display.max_rows', 100)
    pd.set_option('display.max_columns', 10)
    pd.set_option('display.width', 1000)
    
    print(transposed)
    print("=" * 80)
    
    # Suggest geological interpretation rules
    print("\nGeological interpretation guidelines:")
    print(" - Look for clusters with high Sericite / Muscovite -> Phyllic alteration (target core).")
    print(" - Look for clusters with high Alunite / Kaolinite / Clay -> Argillic alteration.")
    print(" - Look for clusters with high Carbonate / Chlorite / Epidote -> Propylitic halo.")
    print(" - Look for clusters with high NDVI / SAVI -> Vegetation (background / cover).")

if __name__ == "__main__":
    main()
