from pathlib import Path
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from sklearn.model_selection import StratifiedKFold

import numpy as np
from sklearn.metrics import roc_auc_score


ROOT = Path(__file__).resolve().parent

#locate the clean data
data_path = ROOT / "data" / "processed" / "v0.1" / "master_v0.1.csv"

#Read the data
master = pd.read_csv(data_path, na_values=["NA"])

print(master.head())
print(master.shape)

#Keep cohort B participants with HbA1c values below 6.5
eligible = master["cohort_b"].eq(True) & (master["LBXGH"]<6.5)

df = master.loc[eligible].copy().reset_index(drop=True)
print("Modeling participants:", len(df))

#check that everyone has an observed FPG result
assert df["fpg_harmonized"].notna().all(), "Some participants are missing FPG values"

#create the binary outcome
df["fpg_ge126"] = (df["fpg_harmonized"] >= 126).astype(int)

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

# inspect the participants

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

    # Check that every participant received a prediction
assert np.isfinite(oof_prob).all(), "Missing validation predictions"
assert (oof_fold >0).all(), "Missing fold assignments"

fold_table = pd.DataFrame(fold_results)

print("\nCross-validation results")
print(fold_table.round(4).to_string(index=False))

print(f"\nMean validation AUC: {fold_table['auc'].mean():.3f}")
print("Participants with validation predictions:", len(oof_prob))