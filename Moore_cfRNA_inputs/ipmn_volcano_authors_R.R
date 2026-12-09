# IPMN vs all other diagnoses differential expression using the authors' R test.
# Run from the project root: R --slave -f Moore_cfRNA_inputs/ipmn_volcano_authors_R.R

project_root <- normalizePath(".")
analysis_dir <- file.path(project_root, "2024_ngolab_cfRNA", "Analysis_Scripts")
output_dir <- file.path(project_root, "Moore_cfRNA_inputs")
setwd(analysis_dir)
source("DE_wilcox.R")

counts <- read.csv("normalized_pdac_genecount.csv.gz", row.names = 1, check.names = FALSE)
meta <- read.csv("pdac_meta.csv", stringsAsFactors = FALSE)
meta$Group[meta$Group == "Benign Pancreas"] <- "Benign"
meta$Group[meta$Group %in% c("Cancer_other", "Islet Cell Tumor")] <- "Other Cancer"
rownames(meta) <- meta$SeqID
meta <- meta[colnames(counts), , drop = FALSE]
cedar <- meta$Cohort == "CEDAR"
train_counts <- as.matrix(counts[, cedar, drop = FALSE])
storage.mode(train_counts) <- "numeric"
train_labels <- meta$Group[cedar]

# Match main_script.R's CEDAR training variance filter and DE_wilcox workflow.
variance <- apply(train_counts, 1, var)
train_counts <- train_counts[variance > 1, , drop = FALSE]
DE <- DE_wilcox(train_counts, train_labels == "IPMN")
DE$LogFC <- as.numeric(as.character(DE$LogFC))
DE$LogCPM <- as.numeric(as.character(DE$LogCPM))
DE$PValue <- as.numeric(as.character(DE$PValue))
DE$FDR <- as.numeric(as.character(DE$FDR))
DE <- DE[order(DE$FDR, DE$PValue), ]
DE$significant <- DE$FDR < 0.05
write.csv(DE, file.path(output_dir, "IPMN_vs_all_other_diagnoses_DE.csv"), row.names = FALSE)

# Same volcano axes and FDR cutoff as the paper, with IPMN-specific labels.
fdr_plot <- pmax(DE$FDR, .Machine$double.xmin)
y <- -log2(fdr_plot)
sig <- DE$FDR < 0.05
label_ids <- which(sig)[order(DE$FDR[sig])]
label_ids <- head(label_ids, 18)
draw_volcano <- function() {
  plot(DE$LogFC, y, pch = 16, cex = 0.55,
       col = ifelse(sig, "#c43c39", "black"),
       xlab = "Log2 fold change (IPMN vs not-IPMN)",
       ylab = "-Log2(FDR)", main = "Differential expression: IPMN vs all other diagnoses",
       ylim = c(0, max(max(y, na.rm = TRUE), -log2(0.05) * 1.08)))
  abline(h = -log2(0.05), col = "#c43c39", lwd = 1.5)
  if (length(label_ids)) {
    text(DE$LogFC[label_ids], y[label_ids], labels = DE$genes[label_ids],
         pos = 3, cex = 0.7, xpd = NA)
  }
}
png(file.path(output_dir, "IPMN_vs_all_other_diagnoses_volcano.png"),
    width = 2200, height = 1700, res = 220)
draw_volcano()
dev.off()
svg(file.path(output_dir, "IPMN_vs_all_other_diagnoses_volcano.svg"),
    width = 10, height = 8)
draw_volcano()
dev.off()

cat("CEDAR samples:", sum(cedar), " IPMN:", sum(train_labels == "IPMN"),
    " non-IPMN:", sum(train_labels != "IPMN"), "\n")
cat("Genes tested:", nrow(DE), " FDR < 0.05:", sum(sig), "\n")
cat("Top DE genes:\n")
print(head(DE[, c("genes", "LogFC", "PValue", "FDR")], 20), row.names = FALSE)
cat("Saved volcano plot and DE table in ", output_dir, "\n", sep = "")
