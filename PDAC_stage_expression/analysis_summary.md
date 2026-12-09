# Pooled PDAC stage differential expression

CEDAR and BCC PDAC samples were combined. All available stage-labeled samples were used; there was no train/test split. The supplied cf-normalized counts were transformed as `log2(value + 1)`. For each variable gene, a nested linear-model F test compared `expression ~ cohort` with `expression ~ cohort + categorical stage` (stages I–IV; 3 numerator degrees of freedom). P values were adjusted across tested genes using Benjamini–Hochberg FDR.

Included **41 samples** (1: n=9, 2: n=5, 3: n=14, 4: n=13), comprising BCC: n=21, CEDAR: n=20. Tested **33018 genes** with nonzero expression variance. **0 genes** had FDR < 0.05; **897** had nominal p < 0.05.

The omnibus test asks whether expression differs across any of the four stages after accounting for cohort. Stage 4 minus stage 1 in the results table is an unadjusted descriptive difference of mean log2 normalized expression; it is not the omnibus test effect estimate. The modest sample size and uneven stage representation limit power, especially for stage II.

See `sample_counts_by_cohort_and_stage.csv`, `stage_omnibus_results.csv`, and `top_stage_genes.png`.
