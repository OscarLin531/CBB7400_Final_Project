# CDS Page Test Results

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
| T01 | 6.3, 65, 35, M | p = 26.49%, alert | 26.49%, alert | ✅ |
| T02 | 5.2, 30, 22, F | p = 0.27%, no alert; does not say "normal" | 0.27%, no alert; no "normal" | ✅ ✅ |
| T03 | 5.8, 50, blank BMI, M | "Insufficient information", no probability | as expected | ✅ |
| T04 | 6.5, 50, 28, F | out of scope (diabetes-range text), no probability | as expected | ✅ |
| T05 | 6.4, 50, 28, F | p = 9.89%, alert | 9.89%, alert | ✅ |
| T06a/b | 5.8, 80 / 85, 27, M | both p = 9.72%; age-80 note shown for 85 | 9.72% for both; note shown | ✅ ✅ ✅ |
| T07 | 5.8, 19, 27, M | out of scope (age <20) | as expected | ✅ |
| T08a | 5.9, 50, 32.5, M | p = 7.71% (just below cutoff), no alert | as expected | ✅ |
| T08b | 5.9, 50, 32.6, M | p = 7.74% (just above cutoff), alert | as expected | ✅ |
| T09a/b | 5.9, 55, 30, M / F | M 7.80% alert; F 3.83% no alert (sex encoding correct) | as expected | ✅ ✅ |
| T10 | 6.7, 50, 28, F | out of scope | as expected | ✅ |
| T11 | BMI −5; HbA1c 0 | blocked | values rejected by the input widgets (field stays empty) | ✅ ✅ |
| T12 | "not for clinical use" label | shown on page | **missing** | ❌ |
| T12 | calibration footer (`page_text.md`) | shown on page | **missing** | ❌ |
| T12 | LOINC 4548-4 | shown on page | **only in a hover tooltip** | ❌ |
| T12 | model version | shown on page | **missing** | ❌ |
| T13 | demo cases: page p = script p | — | **not run** (no demo cases in the repo) | — |
| T14 | known diabetes = Yes; pregnant = Yes | out of scope | as expected | ✅ ✅ |
| T14 | pregnancy = Unknown | computes, with caveat | 0.70%, caveat shown | ✅ ✅ |

Every probability shown on the page matches the probability recomputed independently from the saved model bundle
(at the page's 2-decimal display precision). The alert decision uses the unrounded p > cutoff in all cases,
including the two boundary cases.

## Issues for the page author (to fix, then retest)

1. **Required labels missing** (role guide D step 4 and the footer in `page_text.md`): add the
   "Research demonstration only — not for clinical use" label and the calibration footer, show
   LOINC 4548-4 on the page, and show the model version (e.g. `data_version` from the bundle metadata).
2. **Demo cases and screenshots are not in the repo**, although the README mentions four fictional
   cases. Add them (and their screenshots) so T13 can be run.
3. **Pin pandas and numpy** in `requirements.txt` (the model was trained with pandas 2.3.3 and numpy 2.0.2).
   The page works with the newer versions, but unpinned versions weaken reproducibility.
4. Minor: Streamlit 1.68 warns that `use_container_width` is deprecated; use `width="stretch"`.
