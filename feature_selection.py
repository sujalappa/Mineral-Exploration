import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import OUTPUT_FOLDER


# ==========================================================
# Paths
# ==========================================================

PARQUET = os.path.join(
    OUTPUT_FOLDER,
    "PARQUET",
    "normalized_features.parquet"
)

OUTPUT_PARQUET = os.path.join(
    OUTPUT_FOLDER,
    "PARQUET",
    "selected_features.parquet"
)

OUTPUT_CSV = os.path.join(
    OUTPUT_FOLDER,
    "CSV",
    "selected_features.csv"
)

OUTPUT_CORR = os.path.join(
    OUTPUT_FOLDER,
    "correlation_matrix.csv"
)

THRESHOLD = 0.95


# ==========================================================
# Load
# ==========================================================

print("="*70)
print("Loading Features")
print("="*70)

df = pd.read_parquet(PARQUET)

print(df.shape)


# ==========================================================
# Correlation
# ==========================================================

corr = df.corr().abs()

corr.to_csv(OUTPUT_CORR)

print("\nCorrelation Matrix Saved")


# ==========================================================
# Remove Highly Correlated
# ==========================================================

upper = corr.where(
    np.triu(
        np.ones(corr.shape),
        k=1
    ).astype(bool)
)

drop_cols = [
    column
    for column in upper.columns
    if any(upper[column] > THRESHOLD)
]

print("\nHighly Correlated Features")

for c in drop_cols:
    print(c)

selected = df.drop(columns=drop_cols)

print("\nRemaining Features")

print(selected.columns.tolist())

print("\nShape")

print(selected.shape)


# ==========================================================
# Save
# ==========================================================

selected.to_parquet(
    OUTPUT_PARQUET,
    index=False
)

selected.to_csv(
    OUTPUT_CSV,
    index=False
)

print("\nSaved")

print(OUTPUT_PARQUET)
print(OUTPUT_CSV)


# ==========================================================
# Simple Heatmap
# ==========================================================

plt.figure(figsize=(12,10))

plt.imshow(corr, interpolation="nearest")

plt.xticks(
    range(len(corr.columns)),
    corr.columns,
    rotation=90,
    fontsize=8
)

plt.yticks(
    range(len(corr.columns)),
    corr.columns,
    fontsize=8
)

plt.colorbar()

plt.tight_layout()

plt.savefig(
    os.path.join(
        OUTPUT_FOLDER,
        "correlation_heatmap.png"
    ),
    dpi=300
)

print("\nHeatmap Saved")