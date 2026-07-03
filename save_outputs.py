import os
import json
import pandas as pd


# ==========================================================
# Save Feature Matrix
# ==========================================================

def save_feature_matrix(feature_df, output_folder):

    csv_folder = os.path.join(output_folder, "CSV")
    parquet_folder = os.path.join(output_folder, "PARQUET")

    os.makedirs(csv_folder, exist_ok=True)
    os.makedirs(parquet_folder, exist_ok=True)

    csv_path = os.path.join(csv_folder, "mineral_indices.csv")
    parquet_path = os.path.join(parquet_folder, "mineral_indices.parquet")

    print("\nSaving CSV...")
    feature_df.to_csv(csv_path, index=False)

    print("Saving Parquet...")
    feature_df.to_parquet(parquet_path, index=False)

    print("\nSaved Feature Matrix")

    return csv_path, parquet_path


# ==========================================================
# Save Pixel Locations
# ==========================================================

def save_pixel_locations(rows, cols, output_folder):

    csv_folder = os.path.join(output_folder, "CSV")

    os.makedirs(csv_folder, exist_ok=True)

    pixel_df = pd.DataFrame({
        "Row": rows,
        "Column": cols
    })

    pixel_path = os.path.join(csv_folder, "pixel_locations.csv")

    pixel_df.to_csv(pixel_path, index=False)

    print("Saved Pixel Locations")

    return pixel_path


# ==========================================================
# Save Metadata
# ==========================================================

def save_metadata(meta,
                  rows,
                  cols,
                  feature_df,
                  output_folder):

    metadata = {

        "height": meta["height"],

        "width": meta["width"],

        "valid_pixels": len(rows),

        "features": feature_df.shape[1],

        "feature_names": list(feature_df.columns)

    }

    json_path = os.path.join(
        output_folder,
        "metadata.json"
    )

    with open(json_path, "w") as f:

        json.dump(metadata, f, indent=4)

    print("Saved Metadata")

    return json_path


# ==========================================================
# Wrapper
# ==========================================================

def save_everything(feature_df,
                    rows,
                    cols,
                    meta,
                    output_folder):

    save_feature_matrix(feature_df, output_folder)

    save_pixel_locations(rows, cols, output_folder)

    save_metadata(
        meta,
        rows,
        cols,
        feature_df,
        output_folder
    )

    print("\nEverything Saved Successfully.")