"""Train and internally validate the logistic regression CDS prototype.

Read the v0.1 modeling CSV and its release metadata. Save validation metrics,
out-of-fold predictions, plots, and the fitted model bundle to outputs/role_c/.
"""

from pathlib import Path
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from sklearn.model_selection import StratifiedKFold

import numpy as np
from sklearn.metrics import roc_auc_score

import hashlib
import platform
import json
import warnings
from importlib.metadata import version

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.metrics import confusion_matrix, roc_curve

from sklearn.exceptions import ConvergenceWarning

# Stop training if the model does not converge.
warnings.filterwarnings("error", category=ConvergenceWarning)


ROOT = Path(__file__).resolve().parent

#locate the clean data
data_path = ROOT / "data" / "modeling" / "v0.1" / "modeling_v0.1.csv"

#Read the data
df = pd.read_csv(data_path, na_values=["NA"])
input_metadata = json.loads(
    data_path.with_name("modeling_metadata.json").read_text(encoding="utf-8")
)
modeling_sha256 = hashlib.sha256(data_path.read_bytes()).hexdigest()
if modeling_sha256 != input_metadata["modeling_sha256"]:
    raise ValueError(
        f"SHA-256 mismatch for {data_path.name}. "
        "Use the v0.1 modeling CSV with its matching metadata."
    )

observed_counts = {
    "rows": len(df),
    "positive outcomes": int(df["fpg_ge126"].eq(1).sum()),
    "missing BMI values": int(df["BMXBMI"].isna().sum()),
}
expected_counts = {"rows": 5490, "positive outcomes": 170, "missing BMI values": 56}
for label, expected in expected_counts.items():
    observed = observed_counts[label]
    if observed != expected:
        raise ValueError(
            f"Unexpected modeling data: expected {expected:,} {label}, "
            f"found {observed:,}."
        )

print("Modeling participants:", len(df))

#check that everyone has an observed FPG result
assert df["fpg_harmonized"].notna().all(), "Some participants are missing FPG values"

print("FPG-positive participants:", df["fpg_ge126"].sum())
print("missing BMI values:", df["BMXBMI"].isna().sum())

assert df["RIAGENDR"].isin([1,2]).all(), "Some participants have missing or invalid gender values"

df["female"] = df["RIAGENDR"].map({1: 0, 2: 1})

# X contains four input
features = ["LBXGH", "RIDAGEYR", "BMXBMI", "female"]
X = df[features].copy()

# y contains the binary outcome
y = df["fpg_ge126"].copy()

print("X shape:", X.shape)
print ("y shape:", y.shape)
print ("\nFirst 5 rows of X:\n", X.head())
print ("\n Missing input values:\n", X.isna().sum())

# create processing and modeling pipeline
def make_model():
    return make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(max_iter=1000)

    )

print("\nModel pipeline:\n", make_model())

# set up five fold cross-validation

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=7400)

#storage for out-of-fold predictions
oof_prob = np.full(len(y), np.nan)
oof_alert = np.zeros(len(y), dtype=bool)
oof_fold = np.zeros(len(y), dtype=int)

fold_results = []

for fold, (train_idx, val_idx) in enumerate(cv.split(X, y), start=1):

    X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]
    X_val, y_val = X.iloc[val_idx], y.iloc[val_idx]

    # Create and fit pipeline for this fold
    model = make_model()
    model.fit(X_train, y_train)

    #Select the cutoff using training predictions only.
    train_prob = model.predict_proba(X_train)[:, 1]
    cutoff = float(np.percentile(train_prob, 90))

    #predict participants who were not used for training
    val_prob = model.predict_proba(X_val)[:, 1]
    val_alert = val_prob > cutoff

    # Store each participant's validation result
    oof_prob[val_idx] = val_prob
    oof_alert[val_idx] = val_alert
    oof_fold[val_idx] = fold

    # Evaluate this validation fold
    fold_auc = roc_auc_score(y_val, val_prob)
    fold_results.append({"fold": fold, "cutoff": cutoff, "auc": fold_auc, "alert_rate": val_alert.mean()})

# Check that every participant received a prediction.
assert np.isfinite(oof_prob).all(), "Missing validation predictions"
assert (oof_fold >0).all(), "Missing fold assignments"

fold_table = pd.DataFrame(fold_results)

print("\nCross-validation results")
print(fold_table.round(4).to_string(index=False))

print(f"\nMean validation AUC: {fold_table['auc'].mean():.3f}")
print("Participants with validation predictions:", len(oof_prob))

# compare the model with the HbA1c rule
rule_alert = ((df["LBXGH"] >= 6.0) & (df["LBXGH"] < 6.5)).to_numpy()


# calculate performance measures
def calculate_metrics(name, y_true, alerts):
    tn, fp, fn, tp = confusion_matrix(
        y_true, alerts, labels=[0, 1]
    ).ravel()

    return {
        "method": name,
        "participants": len(y_true),
        "alerts": int(tp + fp),
        "tp": int(tp),
        "fp": int(fp),
        "tn": int(tn),
        "fn": int(fn),
        "sensitivity": float(tp / (tp + fn)),
        "specificity": float(tn / (tn + fp)),
        "ppv": float(tp / (tp + fp)) if tp + fp > 0 else np.nan,
        "alert_rate": float((tp + fp) / len(y_true))
    }


rule_metrics = calculate_metrics("HbA1c >=6.0% rule", y, rule_alert)
model_metrics = calculate_metrics("Logistic regression", y, oof_alert)

mean_auc = float(fold_table["auc"].mean())

comparison = pd.DataFrame([rule_metrics, model_metrics])
comparison["mean_fold_auc"] = [np.nan, mean_auc]

print("\nModel versus HbA1c rule:")
print(comparison.round(4).to_string(index=False))

print(
    "\nDifference in detected FPG-positive participants:",
    model_metrics["tp"] - rule_metrics["tp"]
)

print(
    "Difference in alerts:",
    model_metrics["alerts"] - rule_metrics["alerts"]
)


# create the output folder
output_dir = ROOT / "outputs" / "role_c"
output_dir.mkdir(parents=True, exist_ok=True)


# save the comparison table and fold results
comparison.to_csv(
    output_dir / "model_comparison.csv",
    index=False,
    na_rep="NA"
)

fold_table.to_csv(
    output_dir / "cv_fold_results.csv",
    index=False
)


# save each participant's validation prediction
predictions = df[[
    "cycle", "SEQN", "LBXGH", "RIDAGEYR", "BMXBMI",
    "RIAGENDR", "female", "fpg_harmonized"
]].copy()

predictions["y_true"] = y.to_numpy()
predictions["fold"] = oof_fold
predictions["predicted_probability"] = oof_prob

predictions["cutoff"] = predictions["fold"].map(
    fold_table.set_index("fold")["cutoff"]
)

predictions["model_alert"] = oof_alert.astype(int)
predictions["rule_alert"] = rule_alert.astype(int)

# check that saved alerts use the correct cutoff
assert np.array_equal(
    predictions["predicted_probability"] > predictions["cutoff"],
    oof_alert
), "Saved alerts do not match the fold cutoffs"

predictions.to_csv(
    output_dir / "oof_predictions.csv",
    index=False,
    na_rep="NA"
)


# plot the ROC curve for each validation fold
fig, ax = plt.subplots(figsize=(7, 6))

for row in fold_table.itertuples(index=False):
    mask = oof_fold == row.fold

    fpr, tpr, _ = roc_curve(
        y.to_numpy()[mask],
        oof_prob[mask]
    )

    ax.plot(
        fpr,
        tpr,
        label=f"Fold {row.fold}: AUC = {row.auc:.3f}",
        alpha=0.8
    )

ax.plot(
    [0, 1],
    [0, 1],
    "k--",
    linewidth=1,
    label="Chance"
)

# show the HbA1c rule as one operating point
ax.scatter(
    1 - rule_metrics["specificity"],
    rule_metrics["sensitivity"],
    color="black",
    marker="*",
    s=120,
    zorder=5,
    label="HbA1c >=6.0% rule"
)

ax.set_xlabel("False positive rate")
ax.set_ylabel("Sensitivity")
ax.set_title(
    f"Five-fold validation ROC curves\nMean fold AUC = {mean_auc:.3f}"
)

ax.set_xlim(0, 1)
ax.set_ylim(0, 1.02)
ax.legend(loc="lower right", fontsize=8)

fig.tight_layout()
fig.savefig(output_dir / "roc_curves.png", dpi=300)
plt.close(fig)


# plot the model and rule comparison
metric_names = ["sensitivity", "specificity", "ppv", "alert_rate"]
metric_labels = ["Sensitivity", "Specificity", "PPV", "Alert rate"]

rule_values = [rule_metrics[name] for name in metric_names]
model_values = [model_metrics[name] for name in metric_names]

positions = np.arange(len(metric_names))

fig, ax = plt.subplots(figsize=(8, 5))

rule_bars = ax.bar(
    positions - 0.19,
    rule_values,
    width=0.38,
    label="HbA1c >=6.0% rule",
    color="#64748b"
)

model_bars = ax.bar(
    positions + 0.19,
    model_values,
    width=0.38,
    label="Logistic regression",
    color="#087e8b"
)

ax.bar_label(
    rule_bars,
    labels=[f"{value:.1%}" for value in rule_values],
    padding=3,
    fontsize=8
)

ax.bar_label(
    model_bars,
    labels=[f"{value:.1%}" for value in model_values],
    padding=3,
    fontsize=8
)

ax.set_xticks(positions, metric_labels)
ax.set_ylabel("Proportion")
ax.set_ylim(0, 1.16)
ax.set_title("Unweighted internal validation: model versus rule")
ax.legend(loc="upper center", ncol=2, fontsize=8)

fig.tight_layout()
fig.savefig(output_dir / "model_comparison.png", dpi=300)
plt.close(fig)


# train the final prototype using all eligible participants
final_model = make_model()
final_model.fit(X, y)

# select the final cutoff using full-sample training predictions
final_train_prob = final_model.predict_proba(X)[:, 1]
final_cutoff = float(np.percentile(final_train_prob, 90))

print(f"\nFinal prototype cutoff: {final_cutoff:.6f}")

# the final model is for the CDS prototype
# report performance using the validation results, not these training predictions


# record the package versions
packages = [
    "pandas", "numpy", "scipy",
    "scikit-learn", "matplotlib", "joblib"
]

package_versions = {name: version(name) for name in packages}


# record the data and model information
metadata = {
    "data_version": input_metadata["modeling_data_version"],
    "master_sha256": input_metadata["source_master_sha256"],
    "modeling_sha256": modeling_sha256,
    "participants": len(df),
    "fpg_positive": int(y.sum()),
    "missing_bmi": int(X["BMXBMI"].isna().sum()),
    "features": features,
    "female_encoding": {"male": 0, "female": 1},
    "age_encoding": "80 represents age >=80; cap higher ages at 80",
    "outcome": "Same-visit fpg_harmonized >=126 mg/dL",
    "eligible_population": (
        "Age >=20, no known diabetes, "
        "not known pregnant, HbA1c <6.5%"
    ),
    "cv_folds": cv.n_splits,
    "shuffle": cv.shuffle,
    "random_state": cv.random_state,
    "threshold_selection": "90th percentile of training probabilities",
    "threshold_operator": ">",
    "final_cutoff": final_cutoff,
    "mean_validation_fold_auc": mean_auc,
    "survey_weighted": False,
    "cluster_separated_cv": False,
    "calibration_assessed": False,
    "external_validation": False,
    "logistic_regression_parameters": (
        final_model.named_steps["logisticregression"].get_params()
    ),
    "python_version": platform.python_version(),
    "package_versions": package_versions,
    "prototype_missing_inputs": (
        "Require all four inputs before calculating a probability"
    ),
    "intended_use": (
        "Research demonstration only; "
        "not for clinical use or national prevalence estimates"
    )
}


# save the model, preprocessing, feature order, and cutoff together
bundle = {
    "pipeline": final_model,
    "cutoff": final_cutoff,
    "features": features,
    "metadata": metadata
}

model_path = output_dir / "cds_model.joblib"
joblib.dump(bundle, model_path)


# save model information as a readable JSON file
metadata_path = output_dir / "model_metadata.json"

metadata_path.write_text(
    json.dumps(metadata, indent=2, allow_nan=False),
    encoding="utf-8"
)


# save the dependencies needed to reproduce this run
requirements_text = ""

for name, package_version in package_versions.items():
    requirements_text += f"{name}=={package_version}\n"

requirements_path = output_dir / "requirements-model.txt"
requirements_path.write_text(requirements_text, encoding="utf-8")


# check that the saved model works after loading
loaded = joblib.load(model_path)

loaded_prob = loaded["pipeline"].predict_proba(
    X[loaded["features"]]
)[:, 1]

np.testing.assert_allclose(
    loaded_prob,
    final_train_prob,
    rtol=0,
    atol=1e-12
)

assert loaded["cutoff"] == final_cutoff, "Saved cutoff does not match"

assert np.array_equal(
    loaded_prob > loaded["cutoff"],
    final_train_prob > final_cutoff
), "Saved model alerts do not match"

print("\nSaved model reload check: passed")
print("Results saved to:", output_dir)