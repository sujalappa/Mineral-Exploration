import os
import joblib
import numpy as np
import pandas as pd

from config import OUTPUT_FOLDER

# ----------------------------------------------------
# Try sklearn HDBSCAN first
# ----------------------------------------------------

SKLEARN = True

try:

    from sklearn.cluster import HDBSCAN

except:

    SKLEARN = False

    import hdbscan
    from hdbscan import HDBSCAN


# ==========================================================
# PATHS
# ==========================================================

FEATURE_FILE = os.path.join(
    OUTPUT_FOLDER,
    "PARQUET",
    "selected_features.parquet"
)

MODEL_FOLDER = os.path.join(
    OUTPUT_FOLDER,
    "MODELS"
)

CSV_FOLDER = os.path.join(
    OUTPUT_FOLDER,
    "CSV"
)

PARQUET_FOLDER = os.path.join(
    OUTPUT_FOLDER,
    "PARQUET"
)

os.makedirs(MODEL_FOLDER, exist_ok=True)

# ==========================================================
# LOAD
# ==========================================================

print("="*70)
print("Loading Selected Features")
print("="*70)

X = pd.read_parquet(FEATURE_FILE)

print()

print("Shape :", X.shape)

# ==========================================================
# MODEL (Direct HDBSCAN on all local points)
# ==========================================================

print(f"\nRunning direct, exact HDBSCAN on the entire {X.shape[0]:,} local pixels...")

if SKLEARN:
    model = HDBSCAN(
        min_cluster_size=30,
        min_samples=5,
        n_jobs=-1
    )
else:
    model = HDBSCAN(
        min_cluster_size=30,
        min_samples=5,
        prediction_data=True,
        core_dist_n_jobs=-1
    )

labels = model.fit_predict(X)
probability = model.probabilities_ if hasattr(model, "probabilities_") else np.ones(len(X))
outlier = model.outlier_scores_ if hasattr(model, "outlier_scores_") else np.zeros(len(X))

print("Clustering complete.")

# ==========================================================
# SAVE
# ==========================================================

cluster_df = pd.DataFrame({
    "Cluster": labels,
    "Probability": probability,
    "OutlierScore": outlier
})

cluster_df.to_parquet(
    os.path.join(
        PARQUET_FOLDER,
        "cluster_results.parquet"
    ),
    index=False
)

cluster_df.to_csv(
    os.path.join(
        CSV_FOLDER,
        "cluster_results.csv"
    ),
    index=False
)

# Save model directly
joblib.dump(
    {
        "hdbscan_model": model
    },
    os.path.join(
        MODEL_FOLDER,
        "hdbscan.pkl"
    )
)



# ==========================================================
# Statistics
# ==========================================================

clusters = np.unique(labels)

noise = np.sum(labels == -1)

print("\n")

print("="*70)

print("RESULTS")

print("="*70)

print()

print("Clusters Found :", len(clusters)-(-1 in clusters))

print()

print("Noise Pixels :", noise)

print()

print("Noise Percentage :",

      round(

          noise/len(labels)*100,

          2

      ),

      "%"

)

print()

print("Cluster Sizes\n")

stats = []

for c in clusters:

    count = np.sum(labels==c)

    print(f"Cluster {c:>3} : {count:,}")

    stats.append([c,count])

stats = pd.DataFrame(

    stats,

    columns=[

        "Cluster",

        "Pixels"

    ]

)

stats.to_csv(

    os.path.join(

        CSV_FOLDER,

        "cluster_statistics.csv"

    ),

    index=False

)

print()

print("Saved Everything.")