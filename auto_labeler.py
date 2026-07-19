"""
auto_labeler.py
===============
Automatically classifies HDBSCAN clusters into geological alteration types
using rule-based diagnostic scoring on median mineral index signatures.

This eliminates the need for manual cluster interpretation and hardcoded
cluster numbers in the scoring scripts.

Returns a dictionary mapping each cluster_id to its geological label,
prospectivity tier, and scoring parameters.
"""

import os
import pandas as pd
import numpy as np

from config import OUTPUT_FOLDER, CSV_FOLDER

SIGNATURES_FILE = os.path.join(OUTPUT_FOLDER, "cluster_signatures.csv")
MINERAL_INDICES_FILE = os.path.join(CSV_FOLDER, "mineral_indices.csv")
CLUSTER_RESULTS_FILE = os.path.join(CSV_FOLDER, "cluster_results.csv")

# ============================================================
# GEOLOGICAL ALTERATION TYPES & PROSPECTIVITY TIERS
# ============================================================
# Tier 1 = highest copper prospectivity, Tier 5 = lowest

ALTERATION_TYPES = {
    "Phyllic Core": {
        "tier": 1,
        "base_score": 8.5,
        "score_range": 1.5,
        "grading_indices": ["Sericite", "Muscovite"],
        "description": "Sericite-muscovite-pyrite zone (direct copper target)"
    },
    "Gossanous Cap": {
        "tier": 2,
        "base_score": 7.0,
        "score_range": 1.5,
        "grading_indices": ["Gossan", "Ferric Oxides"],
        "description": "Iron oxide weathering crust over sulfide body"
    },
    "Advanced Argillic": {
        "tier": 2,
        "base_score": 7.0,
        "score_range": 1.5,
        "grading_indices": ["Alunite/Kaolinite/Pyrophyllite", "Alteration"],
        "description": "Kaolinite-alunite zone near epithermal/porphyry core"
    },
    "Propylitic Halo": {
        "tier": 3,
        "base_score": 4.5,
        "score_range": 1.5,
        "grading_indices": ["Carbonate/Chlorite/Epidote", "Epidote/Chlorite/Amphibole"],
        "description": "Chlorite-epidote-calcite outer alteration zone"
    },
    "Weak Alteration": {
        "tier": 4,
        "base_score": 2.0,
        "score_range": 2.0,
        "grading_indices": ["Alteration"],
        "description": "Low-grade or transitional alteration"
    },
    "Vegetation/Background": {
        "tier": 5,
        "base_score": 1.0,
        "score_range": 1.0,
        "grading_indices": ["NDVI"],
        "description": "Vegetation cover or unaltered rock"
    }
}


def _safe_ratio(cluster_val, global_val):
    """Compute ratio, handling zeros."""
    if global_val is None or global_val == 0 or np.isnan(global_val):
        return 1.0
    if cluster_val is None or np.isnan(cluster_val):
        return 0.0
    return cluster_val / global_val


def _get_diagnostic_score(cluster_medians, global_medians, indices, weight=1.0):
    """Compute the average ratio for a set of diagnostic indices."""
    ratios = []
    for idx_name in indices:
        c_val = cluster_medians.get(idx_name, None)
        g_val = global_medians.get(idx_name, None)
        if c_val is not None and g_val is not None:
            ratios.append(_safe_ratio(c_val, g_val))
    if not ratios:
        return 0.0
    return weight * np.mean(ratios)


def auto_label_clusters():
    """
    Automatically classify each HDBSCAN cluster into a geological alteration type.
    
    Returns
    -------
    dict : {cluster_id (int): {
        "label": str,
        "tier": int,
        "base_score": float,
        "score_range": float,
        "grading_indices": list[str],
        "description": str,
        "diagnostic_scores": dict  (for debugging/transparency)
    }}
    """
    # ----------------------------------------------------------
    # 1. Load data
    # ----------------------------------------------------------
    if not os.path.exists(SIGNATURES_FILE):
        raise FileNotFoundError(
            f"Cluster signatures not found at {SIGNATURES_FILE}. "
            "Run interpret_clusters.py first."
        )
    
    signatures = pd.read_csv(SIGNATURES_FILE, index_col=0)
    minerals_df = pd.read_csv(MINERAL_INDICES_FILE)
    clusters_df = pd.read_csv(CLUSTER_RESULTS_FILE)
    
    # ----------------------------------------------------------
    # 2. Compute global medians (non-noise pixels only)
    # ----------------------------------------------------------
    non_noise_mask = clusters_df["Cluster"] != -1
    if non_noise_mask.sum() == 0:
        print("WARNING: All pixels are noise. No clusters to label.")
        return {}
    
    non_noise_minerals = minerals_df[non_noise_mask.values]
    global_medians = non_noise_minerals.median().to_dict()
    
    # ----------------------------------------------------------
    # 3. Classify each cluster
    # ----------------------------------------------------------
    cluster_ids = [c for c in signatures.index if int(c) != -1]
    
    results = {}
    
    for cid in cluster_ids:
        cid = int(cid)
        
        # Get this cluster's median values (row in the signatures dataframe)
        cluster_meds = signatures.loc[cid].to_dict()
        
        # Skip metadata rows
        clean_meds = {}
        for k, v in cluster_meds.items():
            if k not in ["PixelCount", "Percentage"]:
                try:
                    clean_meds[k] = float(v)
                except (ValueError, TypeError):
                    clean_meds[k] = 0.0
        
        # ----------------------------------------------------------
        # Compute diagnostic scores for each alteration type
        # ----------------------------------------------------------
        
        # NDVI penalty: only penalize if absolute NDVI is significant (> 0.15)
        abs_ndvi = clean_meds.get("NDVI", 0)
        ndvi_ratio = _safe_ratio(abs_ndvi, global_medians.get("NDVI", 0.1))
        ndvi_penalty = 0.15 * ndvi_ratio if abs_ndvi > 0.15 else 0.0
        
        diag = {}
        
        # Phyllic: high Sericite + Muscovite + Clay, low NDVI
        diag["Phyllic Core"] = (
            _get_diagnostic_score(clean_meds, global_medians, 
                                  ["Sericite", "Muscovite", "Clay Minerals"]) 
            - ndvi_penalty
        )
        
        # Gossanous Cap: high Gossan + Ferric Oxides, low Clay
        clay_ratio = _safe_ratio(
            clean_meds.get("Clay Minerals", 0), 
            global_medians.get("Clay Minerals", 1)
        )
        diag["Gossanous Cap"] = (
            _get_diagnostic_score(clean_meds, global_medians, 
                                  ["Gossan", "Ferric Oxides"])
            + _get_diagnostic_score(clean_meds, global_medians,
                                    ["Hematite", "Goethite"], weight=0.5)
            - 0.1 * clay_ratio
            - ndvi_penalty
        )
        
        # Advanced Argillic: high Alunite/Kaolinite + Alteration
        diag["Advanced Argillic"] = (
            _get_diagnostic_score(clean_meds, global_medians,
                                  ["Alunite/Kaolinite/Pyrophyllite", "Alteration"])
            - ndvi_penalty
        )
        
        # Propylitic Halo: high Carbonate/Chlorite/Epidote
        diag["Propylitic Halo"] = (
            _get_diagnostic_score(clean_meds, global_medians,
                                  ["Carbonate/Chlorite/Epidote", 
                                   "Epidote/Chlorite/Amphibole"])
        )
        
        # Vegetation/Background: only classify as vegetation if absolute NDVI > 0.15
        if abs_ndvi > 0.15:
            diag["Vegetation/Background"] = ndvi_ratio
        else:
            diag["Vegetation/Background"] = 0.0  # Force non-vegetation if NDVI is very low
        
        # ----------------------------------------------------------
        # Pick label with highest diagnostic score
        # ----------------------------------------------------------
        best_label = max(diag, key=diag.get)
        best_score = diag[best_label]
        
        # If no strong signal (all scores ~1.0), label as Weak Alteration
        if best_score < 1.05:
            best_label = "Weak Alteration"
        
        alt_info = ALTERATION_TYPES[best_label]
        
        results[cid] = {
            "label": best_label,
            "tier": alt_info["tier"],
            "base_score": alt_info["base_score"],
            "score_range": alt_info["score_range"],
            "grading_indices": alt_info["grading_indices"],
            "description": alt_info["description"],
            "diagnostic_scores": diag
        }
    
    # ----------------------------------------------------------
    # 4. Resolve tier conflicts (ensure unique base_score ranges)
    # ----------------------------------------------------------
    # Sort clusters by tier (ascending = highest priority first)
    sorted_clusters = sorted(results.items(), key=lambda x: (x[1]["tier"], -max(x[1]["diagnostic_scores"].values())))
    
    # Adjust base scores to avoid overlaps within the same tier
    tier_counts = {}
    for cid, info in sorted_clusters:
        tier = info["tier"]
        if tier not in tier_counts:
            tier_counts[tier] = 0
        # Slight offset for multiple clusters in the same tier
        offset = tier_counts[tier] * 0.3
        results[cid]["base_score"] = max(1.0, info["base_score"] - offset)
        tier_counts[tier] += 1
    
    return results


def print_classification(results):
    """Pretty-print the auto-classification results."""
    print("\n" + "=" * 70)
    print(f"{'AUTOMATIC CLUSTER CLASSIFICATION':^70}")
    print("=" * 70)
    
    # Sort by tier
    sorted_results = sorted(results.items(), key=lambda x: x[1]["tier"])
    
    for cid, info in sorted_results:
        print(f"\n  Cluster {cid}: {info['label']}")
        print(f"    Tier: {info['tier']} | Score Range: {info['base_score']:.1f} - {info['base_score'] + info['score_range']:.1f}")
        print(f"    Grading by: {', '.join(info['grading_indices'])}")
        print(f"    Description: {info['description']}")
        
        # Show diagnostic scores
        diag_str = " | ".join([f"{k}: {v:.3f}" for k, v in info["diagnostic_scores"].items()])
        print(f"    Diagnostics: {diag_str}")
    
    print("\n" + "=" * 70)


def get_core_cluster_ids(results):
    """
    Return cluster IDs sorted by prospectivity tier (best first).
    Useful for generate_quartz_map.py to dynamically pick the best core cluster.
    """
    sorted_results = sorted(results.items(), key=lambda x: x[1]["tier"])
    return [cid for cid, _ in sorted_results]


# ============================================================
# Standalone test
# ============================================================

if __name__ == "__main__":
    from config import POLYGON_COORDS  # just to trigger auto-detect print
    results = auto_label_clusters()
    print_classification(results)
