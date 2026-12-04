# CDS Page Test Plan (expected results written 2026-12-03, before the page was available)

Expected probabilities were computed with the saved model bundle `outputs/role_c/cds_model.joblib`
(script `page_test_expected.py`). Cutoff = 0.0771053204952748; the page alerts **only if p > cutoff**.
Message numbers refer to `page_text.md`. Fill in "Actual" and "Pass" when testing. Report the real number of tests passed.

| ID | Input (HbA1c %, age, BMI, sex) | Expected | Actual | Pass |
|---|---|---|---|---|
| T01 | 6.3, 65, 35, M | p = 0.2649 → alert (msg 1) | | |
| T02 | 5.2, 30, 22, F | p = 0.0027 → no alert (msg 2); must not say "normal" | | |
| T03 | 5.8, 50, **blank**, M | msg 3 "Insufficient information"; no probability shown (no silent imputation) | | |
| T04 | **6.5**, 50, 28, F | msg 4 out of scope; no probability | | |
| T05 | 6.4, 50, 28, F | in scope; p = 0.0989 → alert | | |
| T06a | 5.8, 80, 27, M | p = 0.0972 → alert | | |
| T06b | 5.8, **85**, 27, M | Same as T06a (age capped at 80), p = 0.0972. If the input does not accept 85, check that the UI explains "80 = 80+" | | |
| T07 | 5.8, **19**, 27, M | msg 5 out of scope | | |
| T08a | 5.9, 50, 32.5, M | p = 0.07709 (just below cutoff) → no alert | | |
| T08b | 5.9, 50, 32.6, M | p = 0.07740 (just above cutoff) → alert | | |
| T09a | 5.9, 55, 30, **M** | p = 0.0780 → alert | | |
| T09b | 5.9, 55, 30, **F** | p = 0.0383 → no alert (if this alerts, the sex encoding is reversed) | | |
| T10 | 6.7, 50, 28, F (demo case) | msg 4 out of scope | | |
| T11 | Invalid values (BMI −5, HbA1c 0, text) | Input is rejected or blocked; no probability | | |
| T12 | Any valid input | Page shows "Research demonstration only — not for clinical use", the calibration footer, LOINC 4548-4, and the model version | | |
| T13 | The page's 3–4 demo cases | Page probability equals script probability (≤1e-6) for each case | | |
| T14 | Known diabetes / known pregnancy (if the page asks) | msg 5 out of scope | | |
