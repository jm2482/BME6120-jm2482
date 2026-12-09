#!/usr/bin/env python3
"""Pooled, cohort-adjusted differential expression across PDAC stages."""

from pathlib import Path
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import f
from statsmodels.stats.multitest import multipletests


ROOT = Path(__file__).resolve().parents[1]
INPUT = Path(os.environ.get("MOORE_INPUTS", ROOT.parent / "Moore_cfRNA_inputs")).expanduser().resolve()
OUT = Path(__file__).resolve().parent
STAGES = [1, 2, 3, 4]


def main():
    meta = pd.read_csv(INPUT / "pdac_meta.csv").set_index("SeqID")
    expr = pd.read_csv(INPUT / "normalized_pdac_genecount.csv.gz", index_col=0)
    meta = meta.loc[meta["Group"].eq("PDAC") & meta["Stage"].isin(STAGES)].copy()
    meta["Stage"] = meta["Stage"].astype(int)
    sample_ids = [s for s in expr.columns if s in meta.index]
    meta = meta.loc[sample_ids]
    expr = expr.loc[:, sample_ids]

    # log2 transform the supplied cf-normalized counts; cohort is a nuisance
    # covariate because CEDAR and BCC samples were processed as separate cohorts.
    y = np.log2(expr.to_numpy(dtype=float) + 1.0)
    stage = meta["Stage"].to_numpy()
    cohort = meta["Cohort"].astype(str).to_numpy()
    cohort_levels = sorted(meta["Cohort"].unique())
    cohort_cols = [(cohort == level).astype(float) for level in cohort_levels[1:]]
    stage_cols = [(stage == level).astype(float) for level in STAGES[1:]]
    reduced = np.column_stack([np.ones(len(meta)), *cohort_cols])
    full = np.column_stack([reduced, *stage_cols])

    # Fit all genes together by least squares. The nested F test evaluates the
    # 3-df stage term after accounting for cohort, with no data splitting.
    b_full = np.linalg.lstsq(full, y.T, rcond=None)[0]
    b_reduced = np.linalg.lstsq(reduced, y.T, rcond=None)[0]
    rss_full = np.square(y.T - full @ b_full).sum(axis=0)
    rss_reduced = np.square(y.T - reduced @ b_reduced).sum(axis=0)
    df_num = len(STAGES) - 1
    df_den = len(meta) - full.shape[1]
    usable = np.nanvar(y, axis=1) > 0
    f_stat = np.maximum((rss_reduced[usable] - rss_full[usable]) / df_num, 0) / (
        rss_full[usable] / df_den
    )
    p_values = f.sf(f_stat, df_num, df_den)
    q_values = multipletests(p_values, method="fdr_bh")[1]

    genes = expr.index.to_numpy()[usable]
    result = pd.DataFrame({
        "gene": genes,
        "F_stage_adjusted_for_cohort": f_stat,
        "df_stage": df_num,
        "df_residual": df_den,
        "p_value": p_values,
        "FDR": q_values,
    })
    # Present stage-wise averages on the transformed scale for interpretation.
    for s in STAGES:
        result[f"mean_log2_stage_{s}"] = y[usable][:, stage == s].mean(axis=1)
    result["mean_log2_stage4_minus_stage1"] = (
        result["mean_log2_stage_4"] - result["mean_log2_stage_1"]
    )
    result = result.sort_values(["FDR", "p_value", "gene"])
    result.to_csv(OUT / "stage_omnibus_results.csv", index=False)

    counts = meta.groupby(["Cohort", "Stage"]).size().unstack(fill_value=0)
    counts = counts.reindex(columns=STAGES, fill_value=0)
    counts.to_csv(OUT / "sample_counts_by_cohort_and_stage.csv")

    n_sig = int((result["FDR"] < 0.05).sum())
    n_nominal = int((result["p_value"] < 0.05).sum())
    with (OUT / "analysis_summary.md").open("w") as f_out:
        f_out.write("# Pooled PDAC stage differential expression\n\n")
        f_out.write("CEDAR and BCC PDAC samples were combined. All available stage-labeled samples were used; there was no train/test split. The supplied cf-normalized counts were transformed as `log2(value + 1)`. For each variable gene, a nested linear-model F test compared `expression ~ cohort` with `expression ~ cohort + categorical stage` (stages I–IV; 3 numerator degrees of freedom). P values were adjusted across tested genes using Benjamini–Hochberg FDR.\n\n")
        f_out.write(f"Included **{len(meta)} samples** ({', '.join(f'{s}: n={(stage == s).sum()}' for s in STAGES)}), comprising {', '.join(f'{k}: n={(cohort == k).sum()}' for k in cohort_levels)}. Tested **{len(result)} genes** with nonzero expression variance. **{n_sig} genes** had FDR < 0.05; **{n_nominal}** had nominal p < 0.05.\n\n")
        f_out.write("The omnibus test asks whether expression differs across any of the four stages after accounting for cohort. Stage 4 minus stage 1 in the results table is an unadjusted descriptive difference of mean log2 normalized expression; it is not the omnibus test effect estimate. The modest sample size and uneven stage representation limit power, especially for stage II.\n\n")
        f_out.write("See `sample_counts_by_cohort_and_stage.csv`, `stage_omnibus_results.csv`, and `top_stage_genes.png`.\n")

    top = result.head(20)
    if len(top):
        mat = top[[f"mean_log2_stage_{s}" for s in STAGES]].to_numpy()
        mat = mat - mat.mean(axis=1, keepdims=True)
        fig, ax = plt.subplots(figsize=(7, max(5, 0.28 * len(top))))
        im = ax.imshow(mat, aspect="auto", cmap="RdBu_r", vmin=-np.max(np.abs(mat)), vmax=np.max(np.abs(mat)))
        ax.set_xticks(range(4), [f"Stage {s}" for s in STAGES])
        ax.set_yticks(range(len(top)), top["gene"])
        ax.set_title("Top stage-associated genes\n(row-centered mean log2 normalized expression)")
        fig.colorbar(im, ax=ax, label="Expression relative to gene mean")
        fig.tight_layout()
        fig.savefig(OUT / "top_stage_genes.png", dpi=180)
        plt.close(fig)


if __name__ == "__main__":
    main()
