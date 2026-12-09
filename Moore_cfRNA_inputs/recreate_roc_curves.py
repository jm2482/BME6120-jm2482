#!/usr/bin/env python3
"""Recreate Moore et al. 29-gene ROC comparisons with a Python RF implementation.

Uses the repository's supplied normalized count matrix and metadata. The paper
uses R randomForest/smotefamily; this script uses scikit-learn and a basic SMOTE
interpolator, so curves are an independent approximation, not bit-for-bit R output.
"""
from pathlib import Path
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import auc, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.neighbors import NearestNeighbors


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = Path(os.environ.get("MOORE_INPUTS", ROOT.parent / "Moore_cfRNA_inputs")).expanduser().resolve()
MATRIX = DATA / "normalized_pdac_genecount.csv.gz"
META = DATA / "pdac_meta.csv"
GENES = [
    "GCLC", "CD37", "RPS13", "USP9Y", "FAM117A", "USP9X", "CRP", "MYC",
    "THAP12", "LARP1B", "RAB13", "FOXO1", "MS4A1", "TNFRSF13C", "RPS14",
    "SMAD3", "RIOX1", "ACOT12", "OR4K13", "AFMID", "UTY", "PAX5",
    "SERPINA1", "RPS4X", "SOX9-AS1", "LINC00926", "AC103740.1",
    "AC104109.4", "AC139099.4",
]


def smote_balance(x, y, rng):
    """Interpolate minority observations until classes are balanced."""
    values, counts = np.unique(y, return_counts=True)
    majority = values[np.argmax(counts)]
    target = int(counts.max())
    pieces = [x]
    labels = [y]
    for cls, count in zip(values, counts):
        if cls == majority or count >= target:
            continue
        minority = x[y == cls]
        n_synthetic = target - int(count)
        k = min(5, len(minority) - 1)
        neighbors = NearestNeighbors(n_neighbors=k + 1).fit(minority)
        near = neighbors.kneighbors(return_distance=False)[:, 1:]
        base_ids = rng.integers(0, len(minority), size=n_synthetic)
        neighbor_ids = np.array([rng.choice(near[i]) for i in base_ids])
        fractions = rng.random((n_synthetic, 1))
        synthetic = minority[base_ids] + fractions * (minority[neighbor_ids] - minority[base_ids])
        pieces.append(synthetic)
        labels.append(np.full(n_synthetic, cls, dtype=y.dtype))
    return np.vstack(pieces), np.concatenate(labels)


def fit_predict(x_train, y_train, x_eval, seed):
    rng = np.random.default_rng(seed)
    x_balanced, y_balanced = smote_balance(x_train, y_train, rng)
    model = RandomForestClassifier(
        n_estimators=250,
        max_features=1,
        min_samples_leaf=1,
        bootstrap=True,
        random_state=seed,
        n_jobs=-1,
    )
    model.fit(x_balanced, y_balanced)
    return model.predict_proba(x_eval)[:, list(model.classes_).index(1)]


def main():
    counts = pd.read_csv(MATRIX, index_col=0)
    meta = pd.read_csv(META).set_index("SeqID").loc[counts.columns].copy()
    meta["Group"] = meta["Group"].replace(
        {"Benign Pancreas": "Benign", "Cancer_other": "Other Cancer", "Islet Cell Tumor": "Other Cancer"}
    )
    missing = sorted(set(GENES) - set(counts.index))
    if missing:
        raise ValueError(f"Missing signature genes: {missing}")
    x = np.log1p(counts.loc[GENES].T.to_numpy(dtype=float))
    meta["Cohort"] = meta["Cohort"].to_numpy()
    settings = [
        ("PDAC vs Benign", {"PDAC", "Benign"}),
        ("PDAC vs Non-Cancer", {"PDAC", "Benign", "Pancreatitis", "IPMN"}),
        ("PDAC vs All", set(meta["Group"])),
    ]
    cedar = np.flatnonzero(meta["Cohort"].eq("CEDAR").to_numpy())
    bcc = np.flatnonzero(meta["Cohort"].eq("BCC").to_numpy())

    fig, axes = plt.subplots(2, 3, figsize=(12, 7), sharex=True, sharey=True)
    panels = [("CEDAR 10-fold cross-validation", cedar), ("BCC independent validation", bcc)]
    summary = []
    for row, (cohort_name, cohort_ids) in enumerate(panels):
        for col, (setting_name, included) in enumerate(settings):
            ids = cohort_ids[np.isin(meta.iloc[cohort_ids]["Group"].to_numpy(), list(included))]
            y = meta.iloc[ids]["Group"].eq("PDAC").astype(int).to_numpy()
            if row == 0:
                splitter = StratifiedKFold(n_splits=10, shuffle=True, random_state=5)
                predictions = np.zeros(len(ids), dtype=float)
                for fold, (train_i, valid_i) in enumerate(splitter.split(x[ids], y), start=1):
                    predictions[valid_i] = fit_predict(x[ids][train_i], y[train_i], x[ids][valid_i], 5 + fold)
            else:
                train_ids = cedar[np.isin(meta.iloc[cedar]["Group"].to_numpy(), list(included))]
                train_y = meta.iloc[train_ids]["Group"].eq("PDAC").astype(int).to_numpy()
                predictions = fit_predict(x[train_ids], train_y, x[ids], 50)
            fpr, tpr, _ = roc_curve(y, predictions)
            score = auc(fpr, tpr)
            ax = axes[row, col]
            ax.plot(fpr, tpr, color="#8e2468", lw=2, label=f"AUC = {score:.3f}")
            ax.plot([0, 1], [0, 1], linestyle="--", color="0.55", lw=1)
            ax.set_title(setting_name)
            ax.legend(loc="lower right", frameon=False)
            ax.grid(color="0.9", lw=0.7)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1.02)
            summary.append({"cohort": cohort_name, "comparison": setting_name,
                            "n": len(ids), "PDAC_n": int(y.sum()), "AUC": score})
        axes[row, 0].set_ylabel(f"{cohort_name}\nTrue positive rate")
    for ax in axes[-1]:
        ax.set_xlabel("False positive rate")
    fig.suptitle("PDAC classification from the 29-gene cfRNA signature", y=1.01)
    fig.tight_layout()
    fig.savefig(HERE / "ROC_29genes_recreated.svg", bbox_inches="tight")
    fig.savefig(HERE / "ROC_29genes_recreated.png", dpi=220, bbox_inches="tight")
    pd.DataFrame(summary).to_csv(HERE / "ROC_29genes_AUC_summary.csv", index=False)
    print(pd.DataFrame(summary).to_string(index=False))
    print(f"\nSaved figures and AUC summary in {HERE}")


if __name__ == "__main__":
    main()
