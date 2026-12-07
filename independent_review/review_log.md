# Independent Review Log

Reviewer: Tianxin (Angel) Lu · Repo state reviewed: `main` @ `7148fa0` (PR #7 merged 2026-12-03)
Environment: fresh clone, Python 3.11.18 (Linux), packages pinned from `outputs/role_c/requirements-model.txt`
(pandas 2.3.3, numpy 2.0.2, scikit-learn 1.6.1, joblib 1.5.3). Review date: 2026-12-03.

## 1. Modeling data check — PASS

Script: `check_cohort.py`. Rebuilt cohort B from base NHANES variables in `master_v0.1.csv`
(age ≥20, DIQ010 = 2, RIDEXPRG ≠ 1, RIDSTATR = 2, WTMEC2YR > 0, non-missing SDMVSTRA/SDMVPSU, valid HbA1c, valid FPG, WTSAF2YR > 0), with
my own 2013–14 FPG conversion (1.023 × LBXGLU − 0.5108). I did not use `cohort_b` or `fpg_harmonized`.

| Check | Expected | Independent result | Pass |
|---|---|---|---|
| Master SHA-256 after rerunning `clean_data.py` | 7ab87b7f… | 7ab87b7f… | PASS |
| Cohort B (row-by-row match with `cohort_b`) | 5,658 | 5,658, identical rows | PASS |
| Excluded for HbA1c ≥6.5% | 168 | 168 | PASS |
| Modeling n / positives / missing BMI | 5,490 / 170 / 56 | 5,490 / 170 / 56 | PASS |
| Same participants as export (cycle + SEQN) | all | 5,490 matched, 0 extra | PASS |
| LBXGH, age, BMI, sex values | identical | identical | PASS |
| Outcome label `fpg_ge126` | identical | identical | PASS |
| Rule baseline (HbA1c ≥6.0%) | 576 alerts, 76 TP | 576, 76 (sens 44.7%, spec 90.6%, PPV 13.2%) | PASS |
| Outcome columns not used as inputs | outcome kept only as label | Outcome columns (`fpg_harmonized`, `fpg_ge126`) are kept for training and checking, but are not used as model inputs | PASS |

**Note (results not affected):** regenerating `modeling_v0.1.csv` in a Linux environment gives
SHA-256 `724a9bdf…`, not the committed `eaba139e…`. The difference is a tiny floating-point difference
in the last digit of `fpg_harmonized` in 26 rows from 2013–14 (max |Δ| = 4×10⁻¹⁴), arising when the CSV
is read or written; the exact cause has not been confirmed. All labels and downstream metrics are identical,
and the master SHA matches. The committed v0.1 CSV remains the shared version.

## 2. Independent recomputation of model metrics — PASS (39/39)

Script: `recompute_metrics.py` (written without reading `train_model.py`). Full table: `metric_comparison.csv`.

(a) **From the saved out-of-fold predictions** (`outputs/role_c/oof_predictions.csv`). I rederived alerts as p > fold cutoff and checked that they match the
`model_alert` column. Each participant appears in exactly one fold (5 × 1,098). Per-fold AUC was averaged,
and the pooled metrics count each person once.
(b) **Refit using the saved fold assignments** (no re-randomization). Median imputation and
standardization were fit within each training fold, and the cutoff was the 90th percentile of training-fold probabilities.
OOF probabilities match the saved ones to within 4×10⁻¹⁶.

| Strategy | Mean fold AUC | Alert rate | Captured /170 | Sens | Spec | PPV | Match? |
|---|---|---|---|---|---|---|---|
| HbA1c ≥6.0% rule | — | 10.5% (576) | 76 | 44.7% | 90.6% | 13.2% | PASS |
| Logistic model | 0.806 | 9.9% (544) | 74 | 43.5% | 91.2% | 13.6% | PASS |

Per-fold AUCs (0.902, 0.734, 0.797, 0.807, 0.791) and per-fold cutoffs all match.
Note for the report: pooled OOF AUC = 0.803. This is not the prespecified metric, so do not report it as the main result.

**Final model bundle** (`cds_model.joblib`): refitting on all 5,490 gives the same cutoff (0.077105)
and the same probabilities (max |Δ| 6×10⁻¹⁶). Features are ordered as [LBXGH, RIDAGEYR, BMXBMI, female] with female = 1.

## 3. Clean rerun following the README — PASS

`clean_data.py` → `export_model_data.py` → 11 unit tests (OK) → `train_model.py`, all run from a fresh clone.
`model_comparison.csv` is byte-identical to the committed file. `cv_fold_results.csv` and `oof_predictions.csv`
differ only at ≤4×10⁻¹⁴, with the same folds and alerts. `train_model.py` reports "Saved model reload check: passed".
Full end-to-end rerun (data → model → CDS page), with PRs #8 and #9 merged locally, completed 2026-12-04 — all steps reproduce; see `page_test_results.md`.

## 4. CDS page tests — round 1: 21/25; round 2 (after fix): 22/25

Tested PR #9 against the pre-written `page_test_plan.md`. All functional checks pass in both rounds:
probabilities match the saved model, the cutoff boundary and sex encoding are correct, and missing or
out-of-scope inputs never produce a probability. After round 1 the calibration note was added (now passes).
The remaining three label checks (exact "not for clinical use" wording, visible LOINC code, model version)
were accepted after discussion with the page author. Demo-case test T13 is deferred to the presentation.
Details: `page_test_results.md`.
