# IPMN classifier using the top 10 IPMN-vs-rest genes and authors' R functions.
# Run from project root: R --slave -f Moore_cfRNA_inputs/ipmn_top10_classifier_authors_R.R

project_root <- normalizePath(".")
analysis_dir <- file.path(project_root, "2024_ngolab_cfRNA", "Analysis_Scripts")
output_dir <- file.path(project_root, "Moore_cfRNA_inputs")
.libPaths(c(file.path(output_dir, "Rlib"), .libPaths()))
setwd(analysis_dir)
source("classification_functions.R")
library(pROC)

genes <- c("ISLR2", "AL360270.2", "LRRC75B", "AP001372.3", "NDUFV2-AS1",
           "C3orf52", "AC105094.2", "TMEM175", "TRHR", "LINC00565")
counts <- read.csv("normalized_pdac_genecount.csv.gz", row.names = 1, check.names = FALSE)
meta <- read.csv("pdac_meta.csv", stringsAsFactors = FALSE)
meta$Group[meta$Group == "Benign Pancreas"] <- "Benign"
meta$Group[meta$Group %in% c("Islet Cell Tumor", "Cancer_other")] <- "Other Cancer"
rownames(meta) <- meta$SeqID
meta <- meta[colnames(counts), , drop = FALSE]
if (length(setdiff(genes, rownames(counts)))) stop("A selected gene is missing from the normalized matrix")

train_ids <- meta$Cohort == "CEDAR"
variances <- apply(counts[genes, train_ids, drop = FALSE], 1, var)
if (any(variances <= 1)) stop("One or more selected genes fail the authors' variance > 1 filter")
counts <- as.matrix(counts[genes, , drop = FALSE])
storage.mode(counts) <- "numeric"
labels_all <- ifelse(meta$Group == "IPMN", "Target", "Control")
params <- list(mtry = 1, replace = TRUE, nodesize = 1, ntree = 250)

# Benign controls; non-cancer controls (benign + pancreatitis); all diagnoses.
# IPMN is positive in each contrast; remaining diagnoses in each set are controls.
comparisons <- list(
  "IPMN vs Benign" = c("Benign", "IPMN"),
  "IPMN vs Non-Cancer" = c("Benign", "Pancreatitis", "IPMN"),
  "IPMN vs All" = unique(meta$Group)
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

  cv <- k_fold_validation(Xtr, Ytr, k = 10, alg = "RF", params = params,
                          useSmote = TRUE, labels = c("Target", "Control"))
  external <- test_validation(Xtr, Ytr, Xva, Yva, alg = "RF", params = params,
                              useSmote = TRUE, labels = c("Target", "Control"))
  score_train <- cv[[2]][, "Target"]
  score_bcc <- external[[2]][, "Target"]
  roc_train <- roc(Ytr == "Target", score_train, quiet = TRUE)
  roc_bcc <- roc(Yva == "Target", score_bcc, quiet = TRUE)
  roc_objects[[nm]] <- list(train = roc_train, bcc = roc_bcc)

  best <- coords(roc_train, "best", best.method = "youden",
                 ret = c("threshold", "sensitivity", "specificity"), transpose = FALSE)
  cutoff <- as.numeric(best[1, "threshold"])
  get_stats <- function(y, score) {
    pred <- score >= cutoff
    c(sensitivity = sum(pred & y == "Target") / sum(y == "Target"),
      specificity = sum(!pred & y != "Target") / sum(y != "Target"))
  }
  stats_train <- get_stats(Ytr, score_train)
  stats_bcc <- get_stats(Yva, score_bcc)
  metrics[[nm]] <- data.frame(
    comparison = nm,
    cohort = c("CEDAR 10-fold CV", "BCC external validation"),
    AUC = c(as.numeric(auc(roc_train)), as.numeric(auc(roc_bcc))),
    IPMN_n = c(sum(Ytr == "Target"), sum(Yva == "Target")),
    control_n = c(sum(Ytr != "Target"), sum(Yva != "Target")),
    CEDAR_Youden_threshold = cutoff,
    sensitivity = c(stats_train["sensitivity"], stats_bcc["sensitivity"]),
    specificity = c(stats_train["specificity"], stats_bcc["specificity"])
  )
}

png(file.path(output_dir, "IPMN_top10_gene_ROC_R.png"), width = 2400, height = 1500, res = 200)
par(mfrow = c(2, 3), mar = c(4, 4, 3, 1))
for (cohort in c("train", "bcc")) {
  for (nm in names(comparisons)) {
    ro <- roc_objects[[nm]][[cohort]]
    plot(1 - ro$specificities, ro$sensitivities, type = "s", xlim = c(0, 1), ylim = c(0, 1),
         col = if (cohort == "train") "#2878a5" else "#c43c39", lwd = 3,
         xlab = "1 - Specificity", ylab = "Sensitivity",
         main = paste(nm, if (cohort == "train") "(CEDAR CV)" else "(BCC validation)"))
    abline(a = 0, b = 1, lty = 2, col = "grey65")
    legend("bottomright", legend = sprintf("AUC = %.3f", as.numeric(auc(ro))), bty = "n")
  }
}
dev.off()
write.csv(do.call(rbind, metrics), file.path(output_dir, "IPMN_top10_gene_ROC_R_metrics.csv"), row.names = FALSE)
cat("Top 10 genes:", paste(genes, collapse = ", "), "\n")
print(do.call(rbind, metrics), row.names = FALSE)
cat("Saved authors' R-function ROC curves and metrics in ", output_dir, "\n", sep = "")
