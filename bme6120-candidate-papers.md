# BME 6120 Project 4: Candidate Papers


## Candidate 3: Moore et al. 2025, Nature Communications

Moore TW, Spiliotopoulos E, Callahan RL, …, Sears RC, Morgan TK, Ngo TTM. *Cell free RNA detection of pancreatic cancer in pre diagnostic high risk and symptomatic patients.* Nature Communications 16:7345, 2025 (accepted July 24, 2025). DOI [10.1038/s41467-025-62685-y](https://doi.org/10.1038/s41467-025-62685-y). Thuy Ngo lab, Oregon Health & Science University.

**What it is.** Plasma cell-free RNA sequencing of 248 patients referred for endoscopic ultrasound biopsy of the pancreas: a training cohort (CEDAR, 153 patients) and an independent validation cohort (BCC, 95 patients). The authors normalize the counts with their own method, find genes that separate pancreatic cancer (PDAC) from benign disease, pancreatitis, IPMN and other cancers, build a classifier, and compare it with the clinical marker CA19-9. Analysis is in R.

**Why it fits the class.** It meets every selection rule, and it is the best match so far for "clear instructions". The raw count matrix, metadata and reference files are in the GitHub repo. The README says one script, `main_script.R`, rebuilds every result and figure in under 10 minutes, and it ships the authors' figures for comparison. Random seeds are set.

**Where the data are**

| Source | What it holds | Size |
| --- | --- | --- |
| GitHub [ohsu-cedar-comp-hub/2024_ngolab_cfRNA](https://github.com/ohsu-cedar-comp-hub/2024_ngolab_cfRNA) | `Analysis_Scripts/`: raw gene counts (56,607 genes × 248 samples), metadata, QC metrics, survival table, healthy-donor reference counts, Human Protein Atlas tissue matrix, and the R scripts. `Figures/`: the authors' output figures. `cfRNA_pipeline/`: the Snakemake pipeline from reads to counts | 62 MB without git history |
| Zenodo [10.5281/zenodo.15678348](https://doi.org/10.5281/zenodo.15678348) | Archived copy of the code | Not checked |
| SRA PRJNA1135202 (patients) and PRJNA1199029 (healthy-donor reference) | Raw reads | Not needed; do not download |

I cloned the repo on Nov 16, 2026 and read it, but ran nothing. The metadata match the paper's cohort sizes exactly: CEDAR 153 (48 benign, 59 pancreatitis, 16 IPMN, 20 PDAC, 3 islet cell tumor, 7 other cancer) and BCC 95.

**De-identification.** The public metadata drop patient sex and give age only in 10-year bins. No identifiable data are involved; raw reads are not needed.

**Possible targets**

- 29 differentially expressed genes, PDAC against all other diagnoses in the training cohort (Wilcoxon rank-sum, FDR ≤ 0.05), Fig. 3a.
- Training cross-validation AUCs of 0.945, 0.965 and 0.956 for PDAC against benign, non-cancer and all, Fig. 4a–c.
- Independent validation AUCs of 0.904, 0.937 and 0.896 for the same three comparisons, Fig. 5a–c.
- With standard TPM normalization instead, training AUC 0.916 but validation AUC 0.682 (Supp. Figs. S12–13). The repo has a separate script for this, `no_intrinsic_norm.R`.
- CA19-9 at 37 U/ml: NPV 0.942 and 0.935, PPV 0.364 and 0.417 in the two cohorts, Fig. 6a–b.

**Known gaps, found by reading the code**

- **One input path is wrong.** `main_script.R` line 62 reads `../Tissue_RNA_Atlas.csv`, but the repo holds `Analysis_Scripts/Tissue_RNA_Atlas.csv.gz`.
- **Results that need patient sex cannot be reproduced.** The script still uses `meta$Sex` for the male and female AUCs (paper: 0.849 and 0.95) and for the survival model, but sex was removed from the public metadata. Table 1 needs race and sex, also removed.
- **Age is binned, but the code compares it as a number.** `paper_figures.R` splits at age 65 (`>= 65`), while the paper reports patients 66 and older. With bins, only a 66-and-older split is possible.
- **Running the script overwrites the authors' figures,** because it writes to `../Figures/`. Copy that folder first, so the authors' versions are kept for comparison.
- **No package versions.** The README asks for R 4.1 or later and lists no packages. The scripts load about 20, including edgeR and ComplexHeatmap from Bioconductor.

**Possible extensions**

- Repeat the classifier with liver-expressed genes removed, to test the paper's point that much of the signal comes from the liver.
- Compare cf-normalization with TPM on the validation cohort, which the authors report as their key methods result.
- Try a different classifier or feature-selection method and compare validation AUCs.

**Commands**

```bash
mkdir -p moore2025 && cd moore2025
git clone --depth 1 https://github.com/ohsu-cedar-comp-hub/2024_ngolab_cfRNA.git
cd 2024_ngolab_cfRNA
du -sh --exclude=.git .
cp -r Figures Figures_authors          # keep the authors' figures before anything is overwritten

# Fix the one wrong path: put the atlas where main_script.R expects it
gunzip -c Analysis_Scripts/Tissue_RNA_Atlas.csv.gz > Tissue_RNA_Atlas.csv

# R packages the scripts load
Rscript -e 'install.packages(c("MASS","pROC","e1071","umap","tidyverse","randomForest","ggsci","ggpubr","vegan","tableone","survminer","survival","smotefamily","pheatmap","magick","RColorBrewer","HGNChelper","BiocManager"), repos="https://cloud.r-project.org")'
Rscript -e 'BiocManager::install(c("edgeR","ComplexHeatmap"), update=FALSE)'

# Run, and keep the log. Expect it to stop at the first step that needs patient sex.
cd Analysis_Scripts
time Rscript -e 'source("main_script.R"); writeLines(capture.output(sessionInfo()), "../sessionInfo.txt")' 2>&1 | tee ../main_script.log
```

If the run stops at a step that needs `meta$Sex`, record the line, comment out the sex-specific parts, and run again. Then compare the new figures with `Figures_authors/`, especially `AUC_train.svg` and `AUC_val.svg`.

**Questions to answer**

1. Does `main_script.R` run end to end after the two fixes? How long does it take, and how much memory?
2. Are there 29 DE genes? Do the training and validation AUCs match Figs. 4 and 5?
3. Which outputs could not be produced without sex or exact age?
4. Which package versions did the run use (`sessionInfo()`)?

**Check results** (fill in)

| Item | Result |
| --- | --- |
| Date and cluster tested | Nov 16, 2026. **Codespace test**, not the cluster: a GitHub Codespace built from the draft dev container (`python:3.12-bookworm`), 4 cores, 15 GB RAM (more than the 2-core student Codespace), 9.6 GB free on `/workspaces`. Downloads went to `/tmp`, a separate temporary disk, and were deleted afterwards. The test covered the download only. Also cloned on the cluster (cbsuvlaminck6) on Nov 16 and again on Nov 18: same commit `ea83463`, 1 s. |
| Repo size | 62 MB without `.git`, 106 MB with it (shallow clone of commit `ea83463`, June 16, 2025); the clone took 2 s. All `.gz` files pass `gzip -t`. `pdac_genecount.csv.gz` reads as 56,607 genes × 248 samples, and `pdac_meta.csv` has 248 rows: CEDAR 153, BCC 95. The metadata have no sex column, and age is in 10-year bins. `Figures/` holds 22 files. |
| Runs after fixes? Run time, memory | Not run in the Codespace test. |
| Number of DE genes (paper: 29) | Not run in the Codespace test. |
| Training AUCs (paper: 0.945, 0.965, 0.956) | Not run in the Codespace test. |
| Validation AUCs (paper: 0.904, 0.937, 0.896) | Not run in the Codespace test. |
| Outputs that failed or were skipped | Not run in the Codespace test. |
| R and package versions | Not run in the Codespace test. |
| Tools and packages the download needs | `git` only; the data are in the repo. Running the analysis needs R and the packages listed under Commands, which is a separate step from the download. Codespace test: confirmed, `git` only. |
| Problems | None with access. |
| **Verdict** | **Ready** for download; the analysis run is still to do. |

---
