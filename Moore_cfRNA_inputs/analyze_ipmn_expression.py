#!/usr/bin/env python3
"""Test CEDAR IPMN samples against all other diagnoses and save a volcano plot."""

from pathlib import Path
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
from statsmodels.stats.multitest import multipletests


ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("MOORE_INPUTS", ROOT.parent / "Moore_cfRNA_inputs")).expanduser().resolve()
OUT = Path(__file__).resolve().parent


def main():
    counts = pd.read_csv(DATA / "normalized_pdac_genecount.csv.gz", index_col=0)
    meta = pd.read_csv(DATA / "pdac_meta.csv").set_index("SeqID")
    samples = [s for s in counts.columns if s in meta.index and meta.loc[s, "Cohort"] == "CEDAR"]
    meta = meta.loc[samples]
    counts = counts.loc[:, samples]
    is_ipmn = meta["Group"].eq("IPMN").to_numpy()

    values = counts.to_numpy(dtype=float)
    variable = np.var(values, axis=1, ddof=1) > 1
    values = values[variable]
    genes = counts.index.to_numpy()[variable]
    p_values = np.array([
        mannwhitneyu(row[is_ipmn], row[~is_ipmn], alternative="two-sided", method="asymptotic").pvalue
        for row in values
    ])
    fdr = multipletests(p_values, method="fdr_bh")[1]
    log_fc = np.log2(values[:, is_ipmn].mean(axis=1) + 1) - np.log2(values[:, ~is_ipmn].mean(axis=1) + 1)
    result = pd.DataFrame({"gene": genes, "log2_fold_change": log_fc, "p_value": p_values, "FDR": fdr})
    result = result.sort_values(["FDR", "p_value", "gene"])
    result.to_csv(OUT / "IPMN_vs_all_other_diagnoses_DE.csv", index=False)

    y = -np.log10(np.maximum(result["FDR"].to_numpy(), np.finfo(float).tiny))
    significant = result["FDR"].to_numpy() < 0.05
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.scatter(result.loc[~significant, "log2_fold_change"], y[~significant], s=10,
               color="#555555", alpha=0.45, label="FDR ≥ 0.05")
    ax.scatter(result.loc[significant, "log2_fold_change"], y[significant], s=14,
               color="#c43c39", alpha=0.8, label="FDR < 0.05")
    ax.axhline(-np.log10(0.05), color="#c43c39", linestyle="--", linewidth=1)
    ax.set_xlabel("log2 fold change (IPMN vs other CEDAR diagnoses)")
    ax.set_ylabel("−log10(FDR)")
    ax.set_title("CEDAR differential expression: IPMN vs all other diagnoses")
    ax.legend(frameon=False)
    ax.grid(color="0.92", linewidth=0.7)
    fig.tight_layout()
    fig.savefig(OUT / "IPMN_vs_all_other_diagnoses_volcano.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    print(f"Tested {len(result)} genes across {len(samples)} CEDAR samples "
          f"({is_ipmn.sum()} IPMN); {significant.sum()} genes have FDR < 0.05.")
    print(result.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
