"""Regenerate PDAC ROC curves using the requested five-gene panel.

Uses the authors' normalized counts, CEDAR 10-fold training CV, BCC external
validation, and RF settings (250 trees, mtry=1, bootstrap, leaf size=1).
Python implementation approximates the authors' R randomForest/SMOTE workflow.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import auc, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.neighbors import NearestNeighbors


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "2024_ngolab_cfRNA" / "Analysis_Scripts"
OUT = Path(__file__).resolve().parent
GENES = ["PAX5", "MS4A1", "TNFRSF13C", "CD37", "OR4K13"]


def smote_balance(x, y, seed):
    """Balance a binary training fold by interpolating minority neighbors."""
    rng = np.random.default_rng(seed)
    classes, counts = np.unique(y, return_counts=True)
    minority = classes[np.argmin(counts)]
    majority_n = int(counts.max())
    minority_x = x[y == minority]
    needed = majority_n - len(minority_x)
    if needed <= 0 or len(minority_x) < 2:
        return x, y
    k = min(5, len(minority_x) - 1)
    nn = NearestNeighbors(n_neighbors=k + 1).fit(minority_x)
    neighbors = nn.kneighbors(return_distance=False)[:, 1:]
    synth = np.empty((needed, x.shape[1]))
    for i in range(needed):
        anchor = rng.integers(len(minority_x))
        neighbor = minority_x[neighbors[anchor, rng.integers(k)]]
        synth[i] = minority_x[anchor] + rng.random() * (neighbor - minority_x[anchor])
    return np.vstack([x, synth]), np.concatenate([y, np.repeat(minority, needed)])


def fit_predict(x_train, y_train, x_eval, seed):
    x_bal, y_bal = smote_balance(x_train, y_train, seed)
    model = RandomForestClassifier(
        n_estimators=250,
        max_features=1,
        min_samples_leaf=1,
        bootstrap=True,
        random_state=seed,
        n_jobs=-1,
    )
    model.fit(x_bal, y_bal)
    return model.predict_proba(x_eval)[:, list(model.classes_).index("PDAC")]


def add_roc(ax, y, scores, label, color):
    fpr, tpr, _ = roc_curve(y == "PDAC", scores)
    value = auc(fpr, tpr)
    ax.plot(fpr, tpr, color=color, lw=2, label=f"{label} (AUC={value:.3f})")
    return value


def main():
    counts = pd.read_csv(DATA / "normalized_pdac_genecount.csv.gz", index_col=0)
    meta = pd.read_csv(DATA / "pdac_meta.csv").set_index("SeqID")
    missing = sorted(set(GENES) - set(counts.index))
    if missing:
        raise ValueError(f"Selected genes missing from normalized counts: {missing}")
    samples = [s for s in counts.columns if s in meta.index]
    x = np.log1p(counts.loc[GENES, samples].T.astype(float))
    meta = meta.loc[samples].copy()
    meta["Group"] = meta["Group"].replace(
        {"Benign Pancreas": "Benign", "Cancer_other": "Other Cancer", "Islet Cell Tumor": "Other Cancer"}
    )
    meta["Cohort"] = meta["Cohort"].str.upper()
    train = meta["Cohort"].eq("CEDAR").to_numpy()
    val = meta["Cohort"].eq("BCC").to_numpy()
    y_all = meta["Group"].to_numpy()
    x_all = x.to_numpy()
    contrasts = {
        "PDAC vs Benign": {"Benign", "PDAC"},
        "PDAC vs Non-Cancer": {"Benign", "Pancreatitis", "IPMN", "PDAC"},
        "PDAC vs All": set(meta["Group"]),
    }
    colors = {"CEDAR 10-fold CV": "#2878a5", "BCC external validation": "#c43c39"}
    auc_rows = []
    fig, axes = plt.subplots(2, 3, figsize=(13, 8), sharex=True, sharey=True)
    for col, (contrast, groups) in enumerate(contrasts.items()):
        for row, (cohort_name, cohort_mask) in enumerate(
            [("CEDAR 10-fold CV", train), ("BCC external validation", val)]
        ):
            keep = cohort_mask & np.isin(y_all, list(groups))
            xx, yy = x_all[keep], y_all[keep]
            if row == 0:
                scores = np.zeros(len(yy))
                cv = StratifiedKFold(n_splits=10, shuffle=True, random_state=5)
                for fold, (fit_idx, test_idx) in enumerate(cv.split(xx, yy), start=1):
                    scores[test_idx] = fit_predict(xx[fit_idx], yy[fit_idx], xx[test_idx], seed=fold * 5)
            else:
                train_keep = train & np.isin(y_all, list(groups))
                scores = fit_predict(x_all[train_keep], y_all[train_keep], xx, seed=50)
            ax = axes[row, col]
            value = add_roc(ax, yy, scores, cohort_name, colors[cohort_name])
            auc_rows.append({"contrast": contrast, "cohort": cohort_name, "AUC": value,
                             "n": len(yy), "PDAC_n": int(np.sum(yy == "PDAC")),
                             "control_n": int(np.sum(yy != "PDAC"))})
            ax.plot([0, 1], [0, 1], "--", color="0.65", lw=1)
            ax.set_title(contrast)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1.02)
            ax.grid(alpha=0.2)
            if row == 0:
                ax.legend(loc="lower right", fontsize=8)
            if col == 0:
                ax.set_ylabel(f"{cohort_name}\nSensitivity")
            if row == 1:
                ax.set_xlabel("1 − Specificity")
    fig.suptitle("PDAC classification using five selected cfRNA genes", fontsize=15)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(OUT / "PDAC_five_gene_ROC.png", dpi=220, bbox_inches="tight")
    fig.savefig(OUT / "PDAC_five_gene_ROC.svg", bbox_inches="tight")
    results = pd.DataFrame(auc_rows)
    results.to_csv(OUT / "PDAC_five_gene_ROC_AUC.csv", index=False)
    print(results.to_string(index=False))
    print(f"Saved ROC plots and AUC table in {OUT}")


if __name__ == "__main__":
    main()
