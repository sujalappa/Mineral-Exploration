import pandas as pd
import numpy as np
from tqdm import tqdm

from config import INDEX_CSV, OUTPUT_FOLDER
from formula_parser import evaluate_formula
from hyperion_loader import load_hyperion_cube
from save_outputs import save_everything


# ==========================================================
# Compute All Indices
# ==========================================================

def compute_indices(radiance):

    print("=" * 70)
    print("Reading Hyperion Index CSV")
    print("=" * 70)

    df = pd.read_csv(INDEX_CSV)

    print(f"\nFound {len(df)} indices.\n")

    result = {}

    for _, row in tqdm(df.iterrows(), total=len(df)):

        name = str(row["Index Name"]).strip()

        formula = str(row["Hyperion Formula"]).strip()

        # Skip unavailable formulas
        if (
            formula == ""
            or formula.upper() == "NOT AVAILABLE"
            or formula.lower() == "nan"
        ):
            print(f"Skipping : {name}")
            continue

        try:

            values = evaluate_formula(formula, radiance)

            values = np.asarray(values, dtype=np.float32)

            values[np.isinf(values)] = np.nan

            result[name] = values

            print(f"✓ {name}")

        except Exception as e:

            print("\n" + "=" * 70)
            print(f"ERROR : {name}")
            print("=" * 70)
            print("Formula:")
            print(formula)
            print("\nException:")
            print(e)
            print("=" * 70)

    print("\nCreating Feature DataFrame...")

    feature_df = pd.DataFrame(result)

    print("\nFinished.")

    print(f"\nShape : {feature_df.shape}")

    return feature_df


# ==========================================================
# Main
# ==========================================================

def main():

    (
        radiance,
        rows,
        cols,
        mask,
        meta,
        transform,
        crs
    ) = load_hyperion_cube()

    feature_df = compute_indices(radiance)

    print("\nSaving Outputs...")

    save_everything(
        feature_df=feature_df,
        rows=rows,
        cols=cols,
        meta=meta,
        output_folder=OUTPUT_FOLDER
    )

    print("\nFirst 5 Rows\n")

    print(feature_df.head())

    print("\nSummary Statistics\n")

    print(feature_df.describe())

    print("\nEverything completed successfully.")


# ==========================================================
# Entry Point
# ==========================================================

if __name__ == "__main__":
    main()