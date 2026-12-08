# Predicting Diabetes-Range Fasting Glucose After a Sub-Threshold HbA1c

CBB 7400 Final Project

Among adults with HbA1c below 6.5%, we use HbA1c, age, BMI, and sex to predict
whether same-visit fasting plasma glucose (FPG) is at least 126 mg/dL. A CDS
prototype helps clinicians consider whether to request an FPG test. The
project follows the team roles guide v2.0.

The model is logistic regression with five-fold internal validation,
compared with the rule “suggest FPG testing when HbA1c is at least 6.0%.” Results
are unweighted sample results, not national estimates. A screening result does
not confirm diabetes. The model does not predict future diabetes.

## Data and setup

We use NHANES 2013–2014, 2015–2016, and 2017–2018. All 24 raw XPT files are
included under `data/raw/`. The eight modules per cycle are DEMO, DIQ, GHB, GLU,
FASTQX, HIQ, HUQ, and BMX. Original files are unchanged. Official documentation
links are in [processing details](data_cleaning/PROCESSING.md#sources).

Run from the repository root:

```bash
python3 -m pip install -r data_cleaning/requirements.txt
python3 data_cleaning/clean_data.py
python3 data_cleaning/export_model_data.py
python3 -m unittest discover -s data_cleaning/tests -v
```

The master has 29,400 participants. The shared modeling export has 5,490
participants, 170 FPG-positive outcomes, and 56 missing BMI values. The export
keeps missing BMI for processing within training folds.

Use the committed modeling CSV as the shared v0.1 input. Rerunning the data
scripts replaces generated files and metadata. Small floating-point differences
may change the exported CSV checksum. Check any changes before committing.

## Train the model

Use Python 3.11, the version used for the reviewed run. From the repository root,
install the pinned model dependencies and run training:

```bash
python3 -m pip install -r outputs/role_c/requirements-model.txt
python3 train_model.py
```

The script checks the v0.1 modeling CSV against its metadata and validates the
cohort counts before training. Results are saved in `outputs/role_c/`, including
the fold results, model-versus-rule comparison, out-of-fold predictions, plots,
fitted model bundle, and run metadata.

## Team files

- [Data preparation and handoff](data_cleaning/README.md)
- [Processing details, fields, and Methods draft](data_cleaning/PROCESSING.md)
- [Figure 1: sample selection](data/modeling/v0.1/figure1_sample_flow.svg)
- [Study definition](study_definition.md)
- [LOINC mapping](loinc_mapping.md)
- [Page text](page_text.md)

C and E should use `data/modeling/v0.1/modeling_v0.1.csv` with its matching
metadata. D should use the [modeling columns table](data_cleaning/PROCESSING.md#modeling-columns)
for input units and codes. The data handoff, model
metrics, and CDS page were independently checked. Page testing passed 22 of
25 checks. Three display-label checks did not pass. Demo-case testing was not
completed. See the [review log](independent_review/review_log.md) for details.


## CDS prototype

Use Python 3.11. Install dependencies and run from the repository root:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app loads `outputs/role_c/cds_model.joblib`.
It requires HbA1c, age, BMI, sex, and eligibility answers.
Missing inputs and out-of-scope cases do not receive predictions.

Demonstration cases (an alert, no alert, missing BMI, and HbA1c outside
the model scope) are shown in the presentation.
Page test results are in
[independent_review/page_test_results.md](independent_review/page_test_results.md).
