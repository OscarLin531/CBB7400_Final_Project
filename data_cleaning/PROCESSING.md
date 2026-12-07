# Data processing details

Version v0.1. Counts are unweighted. Independently verified by the team; see
[review_log.md](../independent_review/review_log.md).

## Cleaning rules

We combine NHANES 2013–2014, 2015–2016, and 2017–2018. Within each cycle,
DEMO is left joined to DIQ, GHB, GLU, FASTQX, HIQ, HUQ, and BMX by SEQN.
The master keeps all 29,400 participants, with one row per `cycle` + `SEQN`.
Source checksums, unique IDs, and join row counts are checked before export.
Raw files remain unchanged.

- **Zero values:** restore tiny XPT reading artifacts to zero. For weights,
  nonnegative values below `1e-10` become zero; for other numeric fields,
  positive values below `1e-70` become zero. Original weight readings are kept
  in the `_read` columns. Missing weights stay missing; negative weights fail.
- **Missing responses:** keep refusal, don't know, missing answers, and absent
  source records separate. Codes are handled per variable, not by a general rule.
  The full [variable dictionary](variable_dictionary.csv) records each rule.
- **Pregnancy:** exclude only `RIDEXPRG=1`. Uncertain or unavailable public
  pregnancy information stays in; it does not prove nonpregnancy.
- **FPG:** keep published `LBXGLU` and create `fpg_harmonized` in mg/dL.
  For 2013–2014, use `1.023 * LBXGLU - 0.5108`. Later cycles use published
  values; 2015–2016 specimens measured on the older instrument were already
  adjusted before release.
- **Fasting:** use FASTQX fasting duration for QC, without adding another
  inclusion cutoff. A glucose result alone does not establish eligibility;
  cohort B also requires positive fasting weight.
- **Other values:** no imputation or lab/BMI outlier deletion in preparation.
  Positive, finite lab results count as available.

## Sample selection

Cohort A requires age ≥20, `DIQ010=2` (explicitly no prior diabetes), no known
pregnancy, `RIDSTATR=2`, positive MEC weight, nonmissing `SDMVSTRA` and
`SDMVPSU`, and valid HbA1c. Cohort B also requires valid harmonized FPG and
positive fasting weight. Required conditions with missing information fail.
Weights remain in the master, including six-year weights calculated by dividing
two-year weights by three. The current model is unweighted.

The modeling export selects `cohort_b == True` and `LBXGH <6.5`. It removes
168 people from B, leaving 5,490: 170 with FPG ≥126 and 5,320 below 126.
All 56 missing BMI values remain. C fits BMI imputation and scaling separately
within each training fold, then applies them to the validation fold.

![Figure 1. Sample selection](../data/modeling/v0.1/figure1_sample_flow.svg)

The [flow table](../data/modeling/v0.1/sample_flow.csv) records each exclusion.
People count at their first failed step. Missing BMI does not cause exclusion.

## Modeling columns

| Column | Meaning and unit or code | Use |
|---|---|---|
| `cycle` | NHANES cycle: 2013-2014, 2015-2016, or 2017-2018 | Tracking only |
| `SEQN` | Participant ID within the cycle | Tracking only |
| `LBXGH` | HbA1c, percent; all values below 6.5 | Model input |
| `RIDAGEYR` | Age, years; 80 means 80 or older | Model input |
| `BMXBMI` | BMI, kg/m²; 56 values are `NA` | Model input |
| `RIAGENDR` | Recorded sex: 1 = male, 2 = female | Categorical model input |
| `fpg_harmonized` | Harmonized fasting plasma glucose, mg/dL | Answer source only |
| `fpg_ge126` | 1 if harmonized FPG ≥126; otherwise 0 | Model outcome |

Only the four marked inputs enter the model. FPG and its label are answers;
IDs and cycle are for tracking. C records any sex encoding used for training.
D uses the units and codes above for page inputs.

## Version and checks

The source is `data/processed/v0.1/master_v0.1.csv`. Its agreed SHA-256 is:

```text
7ab87b7f62a3ee56f059429943dc26bce6ee298bb792ae9e3c88688c56a833aa
```

The exporter checks this hash before selecting participants.
`data/modeling/v0.1/modeling_metadata.json` records the source hash, export hash,
script hash, selection, and counts. Compare `modeling_sha256` with:

```bash
shasum -a 256 data/modeling/v0.1/modeling_v0.1.csv
```

Record that checksum in analysis outputs. Report changes to A so the team can
review a new version together. Existing QC tables under `data/processed/v0.1/qc/`
cover joins, zero repairs, weights, missingness, categories, fasting-source
agreement, and FPG threshold changes. The full master and its metadata remain
unchanged by modeling export.

## Report Methods draft

We combined 24 files from three NHANES cycles (2013–2018) into a 29,400-participant
master table by participant ID within each cycle. We preserved missing responses,
repaired zero-value reading artifacts, and harmonized 2013–2014 fasting plasma
glucose (FPG) as 1.023 × published FPG − 0.5108 mg/dL. The eligible paired-test
sample included adults aged ≥20 years who explicitly reported no prior diabetes
diagnosis, were not known to be pregnant, completed the examination, had valid
HbA1c and FPG results, positive examination and fasting weights, and complete
survey design fields (n=5,658). Restricting HbA1c to <6.5% left 5,490 participants;
170 had FPG ≥126 mg/dL. Inputs were HbA1c, age, BMI, and sex. We retained 56 missing
BMI values for imputation within training folds. The export records the source
master SHA-256 and its own checksum. Model evaluation is unweighted.

## Sources

Source URLs and checksums for all 24 files are in
[`download_manifest.csv`](../download_manifest.csv); each cycle's codebook links
are also recorded in the master's `release_metadata.json`.
Key documentation: [FPG instrument bridge](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/GLU_I.htm)
and [FPG eligibility and published adjustments](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/GLU_J.htm).
