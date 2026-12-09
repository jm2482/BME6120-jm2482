#!/usr/bin/env python3
"""Recreate the PDAC DE bar plot for all 29 classifier genes."""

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
GENES = [
    "GCLC", "CD37", "RPS13", "USP9Y", "FAM117A", "USP9X", "CRP", "MYC",
    "THAP12", "LARP1B", "RAB13", "FOXO1", "MS4A1", "TNFRSF13C", "RPS14",
    "SMAD3", "RIOX1", "ACOT12", "OR4K13", "AFMID", "UTY", "PAX5",
    "SERPINA1", "RPS4X", "SOX9-AS1", "LINC00926", "AC103740.1",
    "AC104109.4", "AC139099.4",
]


def main():
    counts = pd.read_csv(DATA / "normalized_pdac_genecount.csv.gz", index_col=0)
    meta = pd.read_csv(DATA / "pdac_meta.csv").set_index("SeqID")
    samples = [s for s in counts.columns if s in meta.index and meta.loc[s, "Cohort"] == "CEDAR"]
    meta = meta.loc[samples]
    counts = counts.loc[:, samples]
    is_pdac = meta["Group"].eq("PDAC").to_numpy()

    # Match the authors' DE_wilcox workflow: CEDAR only, variance > 1,
    # Wilcoxon rank-sum, log2(mean + 1) effect, and BH FDR over tested genes.
    values = counts.to_numpy(dtype=float)
    variance = np.var(values, axis=1, ddof=1)
    keep = variance > 1
    values = values[keep]
    tested_genes = counts.index.to_numpy()[keep]
    p_values = np.array([
        mannwhitneyu(row[is_pdac], row[~is_pdac], alternative="two-sided", method="asymptotic").pvalue
        for row in values
    ])
    fdr = multipletests(p_values, method="fdr_bh")[1]
    log_fc = np.log2(values[:, is_pdac].mean(axis=1) + 1) - np.log2(values[:, ~is_pdac].mean(axis=1) + 1)
    de = pd.DataFrame({"gene": tested_genes, "log2_fold_change": log_fc, "p_value": p_values, "FDR": fdr})
    missing = sorted(set(GENES) - set(de["gene"]))
    if missing:
        raise ValueError(f"Classifier genes not tested after variance filter: {missing}")
    selected = de.set_index("gene").loc[GENES].reset_index().sort_values("log2_fold_change")
    selected.to_csv(OUT / "PDAC_classifier_29_gene_DE.csv", index=False)

    colors = np.where(selected["log2_fold_change"] >= 0, "#c43c39", "#2878a5")
    fig, ax = plt.subplots(figsize=(12, 10))
    ypos = np.arange(len(selected))
    ax.barh(ypos, selected["log2_fold_change"], color=colors, height=0.78)
    ax.set_yticks(ypos, selected["gene"], fontsize=10)
    ax.axvline(0, color="0.25", lw=1)
    ax.grid(axis="x", color="0.9", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("log2 fold change (PDAC vs other CEDAR diagnoses)")
    ax.set_title("Differential expression of the 29 classifier genes in CEDAR\n"
                 "Wilcoxon rank-sum; color indicates direction of change")
    fig.tight_layout()
    fig.savefig(OUT / "PDAC_top_differential_genes.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"Recreated plot with {len(selected)} classifier genes; "
          f"{(selected['FDR'] < 0.05).sum()} have FDR < 0.05.")
    print(selected[["gene", "log2_fold_change", "FDR"]].to_string(index=False))


if __name__ == "__main__":
    main()
