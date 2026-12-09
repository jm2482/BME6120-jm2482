"""Full 29-gene ROC analysis with IPMN and PDAC as the positive class."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import auc, roc_curve, confusion_matrix
from sklearn.model_selection import StratifiedKFold
from sklearn.neighbors import NearestNeighbors


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "2024_ngolab_cfRNA" / "Analysis_Scripts"
OUT = Path(__file__).resolve().parent
GENES = [
    "GCLC", "CD37", "RPS13", "USP9Y", "FAM117A", "USP9X", "CRP", "MYC",
    "THAP12", "LARP1B", "RAB13", "FOXO1", "MS4A1", "TNFRSF13C", "RPS14",
    "SMAD3", "RIOX1", "ACOT12", "OR4K13", "AFMID", "UTY", "PAX5",
    "SERPINA1", "RPS4X", "SOX9-AS1", "LINC00926", "AC103740.1",
    "AC104109.4", "AC139099.4",
]


def smote_balance(x, y, seed):
    rng = np.random.default_rng(seed)
    classes, counts = np.unique(y, return_counts=True)
    minority = classes[np.argmin(counts)]
    needed = int(counts.max() - counts.min())
    minority_x = x[y == minority]
    if needed <= 0 or len(minority_x) < 2:
        return x, y
    k = min(5, len(minority_x) - 1)
    nn = NearestNeighbors(n_neighbors=k + 1).fit(minority_x)
    neighbors = nn.kneighbors(return_distance=False)[:, 1:]
    synthetic = np.empty((needed, x.shape[1]))
    for i in range(needed):
        anchor = rng.integers(len(minority_x))
        neighbor = minority_x[neighbors[anchor, rng.integers(k)]]
        synthetic[i] = minority_x[anchor] + rng.random() * (neighbor - minority_x[anchor])
    return np.vstack([x, synthetic]), np.r_[y, np.repeat(minority, needed)]


def fit_predict(x_train, y_train, x_eval, seed):
    xb, yb = smote_balance(x_train, y_train, seed)
    model = RandomForestClassifier(
        n_estimators=250, max_features=1, min_samples_leaf=1,
        bootstrap=True, random_state=seed, n_jobs=-1,
    )
    model.fit(xb, yb)
    return model.predict_proba(x_eval)[:, list(model.classes_).index("Target")]


def threshold_stats(y, scores, threshold):
    pred = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(y == "Target", pred, labels=[False, True]).ravel()
    sensitivity = tp / (tp + fn) if tp + fn else np.nan
    specificity = tn / (tn + fp) if tn + fp else np.nan
    return sensitivity, specificity


def main():
    counts = pd.read_csv(DATA / "normalized_pdac_genecount.csv.gz", index_col=0)
    meta = pd.read_csv(DATA / "pdac_meta.csv").set_index("SeqID")
    missing = sorted(set(GENES) - set(counts.index))
    if missing:
        raise ValueError(f"Genes missing from normalized counts: {missing}")
    samples = [sample for sample in counts.columns if sample in meta.index]
    meta = meta.loc[samples].copy()
    meta["Group"] = meta["Group"].replace(
        {"Benign Pancreas": "Benign", "Cancer_other": "Other Cancer", "Islet Cell Tumor": "Other Cancer"}
    )
    meta["Cohort"] = meta["Cohort"].str.upper()
    meta["TargetStatus"] = np.where(meta["Group"].isin(["PDAC", "IPMN"]), "Target", "Control")
    x = np.log1p(counts.loc[GENES, samples].T.astype(float)).to_numpy()
    groups = meta["Group"].to_numpy()
    status = meta["TargetStatus"].to_numpy()
    cedar = meta["Cohort"].eq("CEDAR").to_numpy()
    bcc = meta["Cohort"].eq("BCC").to_numpy()

    # Analogues of the paper's three evaluation sets. In each, IPMN and PDAC
    # are positive; controls are benign only, non-cancer diagnoses, or all others.
    comparisons = {
        "IPMN+PDAC vs Benign": {"Benign", "IPMN", "PDAC"},
        "IPMN+PDAC vs Non-Cancer": {"Benign", "Pancreatitis", "IPMN", "PDAC"},
        "IPMN+PDAC vs All": set(meta["Group"]),
    }
    fig, axes = plt.subplots(2, 3, figsize=(13, 8), sharex=True, sharey=True)
    records = []
    colors = ["#2878a5", "#c43c39"]
    for col, (name, allowed_groups) in enumerate(comparisons.items()):
        allowed = np.isin(groups, list(allowed_groups))
        train_keep = cedar & allowed
        val_keep = bcc & allowed
        xt, yt = x[train_keep], status[train_keep]
        xv, yv = x[val_keep], status[val_keep]

        oof = np.zeros(len(yt))
        cv = StratifiedKFold(n_splits=10, shuffle=True, random_state=5)
        for fold, (fit_idx, test_idx) in enumerate(cv.split(xt, yt), start=1):
            oof[test_idx] = fit_predict(xt[fit_idx], yt[fit_idx], xt[test_idx], seed=fold * 5)
        bcc_scores = fit_predict(xt, yt, xv, seed=50)
        fpr, tpr, thresholds = roc_curve(yt == "Target", oof)
        youden_idx = int(np.argmax(tpr - fpr))
        cutoff = float(thresholds[youden_idx])

        for row, (cohort, yy, scores, color) in enumerate([
            ("CEDAR 10-fold CV", yt, oof, colors[0]),
            ("BCC external validation", yv, bcc_scores, colors[1]),
        ]):
            fpr, tpr, _ = roc_curve(yy == "Target", scores)
            auc_value = auc(fpr, tpr)
            sens, spec = threshold_stats(yy, scores, cutoff)
            ax = axes[row, col]
            ax.plot(fpr, tpr, color=color, lw=2, label=f"AUC={auc_value:.3f}")
            ax.plot([0, 1], [0, 1], "--", color="0.65", lw=1)
            ax.set_title(name)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1.02)
            ax.grid(alpha=0.2)
            ax.legend(loc="lower right", fontsize=9)
            if col == 0:
                ax.set_ylabel(f"{cohort}\nSensitivity")
            if row == 1:
                ax.set_xlabel("1 − Specificity")
            records.append({
                "comparison": name, "cohort": cohort, "AUC": auc_value,
                "target_n": int(np.sum(yy == "Target")),
                "control_n": int(np.sum(yy != "Target")),
                "CEDAR_CV_Youden_threshold": cutoff,
                "sensitivity_at_CEDAR_threshold": sens,
                "specificity_at_CEDAR_threshold": spec,
            })

    fig.suptitle("PDAC + IPMN as target: full 29-gene cfRNA panel", fontsize=15)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(OUT / "PDAC_IPMN_29_gene_ROC.png", dpi=220, bbox_inches="tight")
    fig.savefig(OUT / "PDAC_IPMN_29_gene_ROC.svg", bbox_inches="tight")
    result = pd.DataFrame(records)
    result.to_csv(OUT / "PDAC_IPMN_29_gene_ROC_metrics.csv", index=False)
    print(result.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(f"Saved plots and metrics in {OUT}")


if __name__ == "__main__":
    main()
