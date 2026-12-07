# Data preparation

This folder prepares the shared data under the team roles guide v2.0.
The master has 29,400 participants. The modeling sample has **5,490 participants,
170 FPG-positive outcomes, and 56 missing BMI values**.

## Run

From the repository root:

```bash
python3 -m pip install -r data_cleaning/requirements.txt
python3 data_cleaning/clean_data.py
python3 data_cleaning/export_model_data.py
python3 -m unittest discover -s data_cleaning/tests -v
```

Scripts read local files without downloading. If the agreed master exists,
run only the export script. Rerunning replaces generated outputs.

## Shared outputs

| File | Purpose |
|---|---|
| `data/modeling/v0.1/modeling_v0.1.csv` | Eight-column dataset for C and E |
| `data/modeling/v0.1/modeling_metadata.json` | Version, checksums, and counts |
| `data/modeling/v0.1/figure1_sample_flow.svg` | Figure 1 for report and slides |
| `data/modeling/v0.1/sample_flow.csv` | Counts at each selection step |

The modeling CSV is included in Git. The full master is generated locally under
`data/processed/v0.1/` and ignored by Git; its metadata and QC tables are tracked.

## Handoff

- **C:** use the shared CSV and only HbA1c, age, BMI, and sex as inputs.
  Keep the 56 missing BMI values for imputation within training folds.
- **D:** use the units and codes in the modeling columns table of
  [PROCESSING.md](PROCESSING.md#modeling-columns). Do not request FPG.
- **E:** independently check selection, counts, and checksums. Verified; see
  [review_log.md](../independent_review/review_log.md).
- **F:** use Figure 1 and the [Methods draft](PROCESSING.md#report-methods-draft).

Read [PROCESSING.md](PROCESSING.md) for cleaning rules, sample selection,
modeling fields, checksums, sources, and the report Methods paragraph.
The [CSV dictionary](variable_dictionary.csv) covers every master column.

This is unweighted internal prediction of same-visit FPG ≥126 mg/dL, not a
national estimate or a confirmed diagnosis. The export leaves the master unchanged.
