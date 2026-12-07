# CDS Page Test Results

## Round 1 — 2026-12-04, `candice` @ `7181767`

Tested: `app.py` from branch `candice` @ `7181767` (PR #9), 2026-12-04.
Expected results come from `page_test_plan.md`, which was committed before the page existed.
Tests were run headless with Streamlit `AppTest` (`page_tests.py`). The page was also started with
`streamlit run app.py` following the README, and the server came up without errors.
Environment: fresh clone, Python 3.11.18, packages from the top-level `requirements.txt`
(streamlit 1.68.0, scikit-learn 1.6.1; unpinned pandas resolved to 3.1.2 and numpy to 2.4.6).
Full per-check output: `page_test_results.csv`.

**Result: 21 of 25 checks passed. All functional checks passed. The 4 failures are missing labels.**

| ID | Input (HbA1c, age, BMI, sex) | Expected | Actual | Pass |
|---|---|---|---|---|
| T01 | 6.3, 65, 35, M | p = 26.49%, alert | 26.49%, alert | PASS |
| T02 | 5.2, 30, 22, F | p = 0.27%, no alert; does not say "normal" | 0.27%, no alert; no "normal" | PASS (2 checks) |
| T03 | 5.8, 50, blank BMI, M | "Insufficient information", no probability | as expected | PASS |
| T04 | 6.5, 50, 28, F | out of scope (diabetes-range text), no probability | as expected | PASS |
| T05 | 6.4, 50, 28, F | p = 9.89%, alert | 9.89%, alert | PASS |
| T06a/b | 5.8, 80 / 85, 27, M | both p = 9.72%; age-80 note shown for 85 | 9.72% for both; note shown | PASS (3 checks) |
| T07 | 5.8, 19, 27, M | out of scope (age <20) | as expected | PASS |
| T08a | 5.9, 50, 32.5, M | p = 7.71% (just below cutoff), no alert | as expected | PASS |
| T08b | 5.9, 50, 32.6, M | p = 7.74% (just above cutoff), alert | as expected | PASS |
| T09a/b | 5.9, 55, 30, M / F | M 7.80% alert; F 3.83% no alert (sex encoding correct) | as expected | PASS (2 checks) |
| T10 | 6.7, 50, 28, F | out of scope | as expected | PASS |
| T11 | BMI −5; HbA1c 0 | blocked | values rejected by the input widgets (field stays empty) | PASS (2 checks) |
| T12 | "not for clinical use" label | shown on page | **missing** | FAIL |
| T12 | calibration footer (`page_text.md`) | shown on page | **missing** | FAIL |
| T12 | LOINC 4548-4 | shown on page | **only in a hover tooltip** | FAIL |
| T12 | model version | shown on page | **missing** | FAIL |
| T13 | demo cases: page p = script p | — | **not run** (no demo cases in the repo) | — |
| T14 | known diabetes = Yes; pregnant = Yes | out of scope | as expected | PASS (2 checks) |
| T14 | pregnancy = Unknown | computes, with caveat | 0.70%, caveat shown | PASS (2 checks) |

Every probability shown on the page matches the probability recomputed independently from the saved model bundle
(at the page's 2-decimal display precision). The alert decision uses the unrounded p > cutoff in all cases,
including the two boundary cases.

### Issues raised in the PR #9 review

1. **Required labels missing** (role guide D step 4 and the footer in `page_text.md`): add the
   "Research demonstration only — not for clinical use" label and the calibration footer, show
   LOINC 4548-4 on the page, and show the model version (e.g. `data_version` from the bundle metadata).
2. **Demo cases and screenshots are not in the repo**, although the README mentions four fictional
   cases. Add them (and their screenshots) so T13 can be run.
3. **Pin pandas and numpy** in `requirements.txt` (the model was trained with pandas 2.3.3 and numpy 2.0.2).
   The page works with the newer versions, but unpinned versions weaken reproducibility.
4. Minor: Streamlit 1.68 warns that `use_container_width` is deprecated; use `width="stretch"`.

## Round 2 (retest) — 2026-12-04, `candice` @ `1395437`

Change since round 1: calibration note added ("Calibration has not been assessed.", shown with each probability).
All 25 checks were rerun with the model bundle regenerated in the clean rerun below: **22/25 passed**.
Every functional result is identical to round 1.

| Round-1 issue | Resolution |
|---|---|
| Calibration footer | **Fixed**: T12 calibration check now passes |
| "Not for clinical use" label | **Accepted after discussion with the page author**: the page subtitle "Research CDS Prototype" is treated as the research-use label. T12 still fails on the exact wording |
| LOINC 4548-4 visible on page | **Accepted (nice-to-have)**: still shown only in the HbA1c tooltip |
| Model version shown | **Accepted (nice-to-have)**: not shown |
| Demo cases / screenshots (T13) | **Deferred**: the page author will show demo cases in the presentation. T13 not run |
| Unpinned pandas/numpy | Not changed. In the clean rerun below they resolve to the pinned model versions because `outputs/role_c/requirements-model.txt` is installed alongside |

## Clean rerun from scratch — 2026-12-04

Fresh clone of `main` @ `06e2cf6` merged locally with PR #9 (`candice` @ `1395437`) and PR #8 (`angel`).
Python 3.11.18 on Linux; `pip install -r requirements.txt -r outputs/role_c/requirements-model.txt`
(streamlit 1.68.0, scikit-learn 1.6.1, pandas 2.3.3, numpy 2.0.2).

| Step | Result |
|---|---|
| `clean_data.py` | 29,400 × 56; master SHA-256 `7ab87b7f…` matches |
| `export_model_data.py` | 5,490 / 170 / 56 PASS (CSV SHA differs by a tiny floating-point difference; labels and metrics identical, see `review_log.md`) |
| Unit tests | 11/11 OK |
| `train_model.py` | Mean fold AUC 0.806; model 544 alerts / 74 TP; rule 576 / 76; cutoff 0.077105; `model_comparison.csv` byte-identical to the committed file |
| `streamlit run app.py` | Server starts, health check OK, no errors |
| Page tests on the regenerated bundle | 22/25 (round 2 above) |

## Recheck after review feedback — 2026-12-05, `main` @ `bd479e6` (PR #9 merged)

`page_tests.py` was tightened following review: T11 now passes only when the app runs without error and the
field stays empty; any app exception, missing widget, or accepted value counts as FAIL. A deliberately broken
copy of the page (BMI minimum lowered to −100) correctly fails T11. On the merged page all results are unchanged:
**22/25**, with the same three accepted label items. `check_cohort.py` now also applies `WTMEC2YR > 0` and
non-missing `SDMVSTRA`/`SDMVPSU`; the cohort is unchanged (5,658 → 5,490 / 170 / 56).
