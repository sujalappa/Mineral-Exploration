import os
import joblib
import numpy as np
import pandas as pd

from sklearn.preprocessing import StandardScaler

from config import OUTPUT_FOLDER


# ==========================================================
# Paths
# ==========================================================

PARQUET_FOLDER = os.path.join(OUTPUT_FOLDER, "PARQUET")
CSV_FOLDER = os.path.join(OUTPUT_FOLDER, "CSV")
MODEL_FOLDER = os.path.join(OUTPUT_FOLDER, "MODELS")

os.makedirs(MODEL_FOLDER, exist_ok=True)

PARQUET_FILE = os.path.join(
    PARQUET_FOLDER,
    "mineral_indices.parquet"
)

CSV_FILE = os.path.join(
    CSV_FOLDER,
    "mineral_indices.csv"
)


# ==========================================================
# Load Features
# ==========================================================

def load_features():

    if os.path.exists(PARQUET_FILE):

        print("Loading Parquet...")

        df = pd.read_parquet(PARQUET_FILE)

    else:

        print("Loading CSV...")

        df = pd.read_csv(CSV_FILE)

    return df


# ==========================================================
# Clean Features
# ==========================================================

def clean_features(df):

    print("\nCleaning Data...")

    df = df.replace([np.inf, -np.inf], np.nan)

    print("\nNaN Count")

    print(df.isna().sum())

    # Fill NaN using median

    df = df.fillna(df.median())

    return df


# ==========================================================
# Normalize
# ==========================================================

def normalize(df):

    print("\nStandardizing Features...")

    scaler = StandardScaler()

    X = scaler.fit_transform(df)

    X = pd.DataFrame(
        X,
        columns=df.columns
    )

    return X, scaler


# ==========================================================
# Save
# ==========================================================

def save(X, scaler):

    print("\nSaving Files...")

    parquet_out = os.path.join(
        PARQUET_FOLDER,
        "normalized_features.parquet"
    )

    csv_out = os.path.join(
        CSV_FOLDER,
        "normalized_features.csv"
    )

    scaler_out = os.path.join(
        MODEL_FOLDER,
        "scaler.pkl"
    )

    X.to_parquet(parquet_out, index=False)

    X.to_csv(csv_out, index=False)

    joblib.dump(
        scaler,
        scaler_out
    )

    print("\nSaved:")

    print(parquet_out)

    print(csv_out)

    print(scaler_out)


# ==========================================================
# Main
# ==========================================================

def main():

    df = load_features()

    print("\nOriginal Shape:", df.shape)

    df = clean_features(df)

    X, scaler = normalize(df)

    print("\nNormalized Shape:", X.shape)

    print("\nMean (first 5 features):")

    print(X.mean().head())

    print("\nStd (first 5 features):")

    print(X.std().head())

    save(X, scaler)

    print("\nPreprocessing Complete.")


# ==========================================================

if __name__ == "__main__":

    main()