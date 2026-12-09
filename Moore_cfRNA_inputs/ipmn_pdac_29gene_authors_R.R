# R rerun of the authors' classifier functions with IPMN + PDAC as the target.
# Run from the project root with R --slave -f Moore_cfRNA_inputs/ipmn_pdac_29gene_authors_R.R

project_root <- normalizePath(".")
analysis_dir <- file.path(project_root, "2024_ngolab_cfRNA", "Analysis_Scripts")
output_dir <- file.path(project_root, "Moore_cfRNA_inputs")
local_lib <- file.path(output_dir, "Rlib")
.libPaths(c(local_lib, .libPaths()))
setwd(analysis_dir)

source("classification_functions.R")
library(pROC)

genes <- c(
  "GCLC", "CD37", "RPS13", "USP9Y", "FAM117A", "USP9X", "CRP", "MYC",
  "THAP12", "LARP1B", "RAB13", "FOXO1", "MS4A1", "TNFRSF13C", "RPS14",
  "SMAD3", "RIOX1", "ACOT12", "OR4K13", "AFMID", "UTY", "PAX5",
  "SERPINA1", "RPS4X", "SOX9-AS1", "LINC00926", "AC103740.1",
  "AC104109.4", "AC139099.4"
)

counts <- read.csv("normalized_pdac_genecount.csv.gz", row.names = 1, check.names = FALSE)
meta <- read.csv("pdac_meta.csv", stringsAsFactors = FALSE)
meta$Group[meta$Group == "Benign Pancreas"] <- "Benign"
meta$Group[meta$Group %in% c("Islet Cell Tumor", "Cancer_other")] <- "Other Cancer"
rownames(meta) <- meta$SeqID
meta <- meta[colnames(counts), , drop = FALSE]

missing_genes <- setdiff(genes, rownames(counts))
if (length(missing_genes)) stop("Missing genes: ", paste(missing_genes, collapse = ", "))

# The supplied matrix is the authors' precomputed normalized matrix. Reproduce
# their CEDAR variance filter; the selected 29-gene panel is then held fixed.
train_ids <- meta$Cohort == "CEDAR"
variances <- apply(counts[genes, train_ids, drop = FALSE], 1, var)
if (any(variances <= 1)) stop("One or more selected genes fail the authors' variance > 1 filter")

counts <- as.matrix(counts[genes, , drop = FALSE])
storage.mode(counts) <- "numeric"
labels_all <- ifelse(meta$Group %in% c("IPMN", "PDAC"), "Target", "Control")
params <- list(mtry = 1, replace = TRUE, nodesize = 1, ntree = 250)

comparisons <- list(
  "IPMN+PDAC vs Benign" = c("Benign", "IPMN", "PDAC"),
  "IPMN+PDAC vs Non-Cancer" = c("Benign", "Pancreatitis", "IPMN", "PDAC"),
  "IPMN+PDAC vs All" = unique(meta$Group)
)

metrics <- list()
roc_objects <- list()
for (nm in names(comparisons)) {
  keep <- meta$Group %in% comparisons[[nm]]
  tr <- keep & train_ids
  va <- keep & meta$Cohort == "BCC"
  Xtr <- counts[, tr, drop = FALSE]
  Ytr <- labels_all[tr]
  Xva <- counts[, va, drop = FALSE]
  Yva <- labels_all[va]

  # These are the original functions: log1p, author's seeded fold assignment,
  # multi_smote(), randomForest(), and the CEDAR-trained BCC validation.
  cv <- k_fold_validation(Xtr, Ytr, k = 10, alg = "RF", params = params,
                          useSmote = TRUE, labels = c("Target", "Control"))
  external <- test_validation(Xtr, Ytr, Xva, Yva, alg = "RF", params = params,
                              useSmote = TRUE, labels = c("Target", "Control"))
  scores_train <- cv[[2]][, "Target"]
  scores_bcc <- external[[2]][, "Target"]
  roc_train <- roc(Ytr == "Target", scores_train, quiet = TRUE)
  roc_bcc <- roc(Yva == "Target", scores_bcc, quiet = TRUE)
  roc_objects[[nm]] <- list(train = roc_train, bcc = roc_bcc)

  coords <- coords(roc_train, "best", best.method = "youden",
                   ret = c("threshold", "sensitivity", "specificity"),
                   transpose = FALSE)
  threshold <- as.numeric(coords[1, "threshold"])
  stat <- function(y, score, cutoff) {
    pred <- score >= cutoff
    c(sensitivity = sum(pred & y == "Target") / sum(y == "Target"),
      specificity = sum(!pred & y != "Target") / sum(y != "Target"))
  }
  train_stats <- stat(Ytr, scores_train, threshold)
  bcc_stats <- stat(Yva, scores_bcc, threshold)
  metrics[[nm]] <- data.frame(
    comparison = nm,
    cohort = c("CEDAR 10-fold CV", "BCC external validation"),
    AUC = c(as.numeric(auc(roc_train)), as.numeric(auc(roc_bcc))),
    target_n = c(sum(Ytr == "Target"), sum(Yva == "Target")),
    control_n = c(sum(Ytr != "Target"), sum(Yva != "Target")),
    CEDAR_Youden_threshold = threshold,
    sensitivity = c(train_stats["sensitivity"], bcc_stats["sensitivity"]),
    specificity = c(train_stats["specificity"], bcc_stats["specificity"])
  )
}

png(file.path(output_dir, "PDAC_IPMN_29_gene_ROC_R.png"), width = 2400, height = 1500, res = 200)
par(mfrow = c(2, 3), mar = c(4, 4, 3, 1))
for (cohort in c("train", "bcc")) {
  for (nm in names(comparisons)) {
    ro <- roc_objects[[nm]][[cohort]]
    plot(ro, legacy.axes = TRUE, identity = FALSE,
         col = if (cohort == "train") "#2878a5" else "#c43c39",
         lwd = 3, main = paste(nm, if (cohort == "train") "(CEDAR CV)" else "(BCC validation)"),
         xlab = "1 - Specificity", ylab = "Sensitivity")
    abline(a = 0, b = 1, lty = 2, col = "grey65")
    legend("bottomright", legend = sprintf("AUC = %.3f", as.numeric(auc(ro))), bty = "n")
  }
}
dev.off()

write.csv(do.call(rbind, metrics), file.path(output_dir, "PDAC_IPMN_29_gene_R_metrics.csv"), row.names = FALSE)
print(do.call(rbind, metrics), row.names = FALSE)
cat("Saved authors' R-function ROC curves and metrics under ", output_dir, "\n", sep = "")
