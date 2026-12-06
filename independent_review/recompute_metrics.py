"""Independently recompute the model performance metrics.
(a) from the saved out-of-fold predictions file; (b) by refitting the prespecified model
using the saved fold assignments (no re-randomization). Written without reading train_model.py."""
import sys, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

oof_path, model_csv, cmp_path, fold_path = sys.argv[1:5]
oof = pd.read_csv(oof_path)
c_cmp = pd.read_csv(cmp_path).set_index("method")
c_fold = pd.read_csv(fold_path).set_index("fold")

def pooled(alert, y):
    a, y = np.asarray(alert, bool), np.asarray(y, bool)
    tp, fp = (a & y).sum(), (a & ~y).sum()
    tn, fn = (~a & ~y).sum(), (~a & y).sum()
    return dict(alerts=a.sum(), tp=tp, fp=fp, tn=tn, fn=fn, sensitivity=tp/(tp+fn),
                specificity=tn/(tn+fp), ppv=tp/(tp+fp), alert_rate=a.mean())

rows = []
def compare(label, mine, c_row):
    for k, v in mine.items():
        cv = c_row[k]
        ok = np.isclose(float(v), float(cv), rtol=0, atol=1e-9)
        rows.append(dict(check=label, metric=k, original=cv, recomputed=v, match=ok))

# ---- (a) from the saved OOF file
y = oof.y_true.values
# re-derive alert myself from probability and fold cutoff, rather than trusting model_alert column
my_alert = oof.predicted_probability > oof.cutoff
print("model_alert column consistent with p > cutoff:", (my_alert == oof.model_alert.astype(bool)).all())
print("each person in exactly one fold:", oof.SEQN.astype(str).add(oof.cycle).is_unique, oof.fold.value_counts().sort_index().to_dict())
fold_auc = {f: roc_auc_score(g.y_true, g.predicted_probability) for f, g in oof.groupby("fold")}
mean_auc = np.mean(list(fold_auc.values()))
pooled_auc = roc_auc_score(y, oof.predicted_probability)
compare("OOF file: model", {**pooled(my_alert, y), "mean_fold_auc": mean_auc}, c_cmp.loc["Logistic regression"])
my_rule = oof.LBXGH >= 6.0
print("rule_alert column consistent with HbA1c>=6.0:", (my_rule == oof.rule_alert.astype(bool)).all())
compare("OOF file: rule", pooled(my_rule, y), c_cmp.loc["HbA1c >=6.0% rule"])
for f, a in fold_auc.items():
    rows.append(dict(check=f"OOF file: fold {f}", metric="auc", original=c_fold.loc[f, "auc"], recomputed=a,
                     match=np.isclose(a, c_fold.loc[f, "auc"], atol=1e-9)))
print(f"pooled OOF AUC (for reference only; NOT the reported metric) = {pooled_auc:.4f}")

# ---- (b) refit with the saved folds, from the shared modeling CSV
d = pd.read_csv(model_csv)
d = d.merge(oof[["cycle", "SEQN", "fold"]], on=["cycle", "SEQN"], how="left", validate="1:1")
assert d.fold.notna().all()
d["female"] = (d.RIAGENDR == 2).astype(int)
X = d[["LBXGH", "RIDAGEYR", "BMXBMI", "female"]].to_numpy(float)
yy = d.fpg_ge126.to_numpy()
p = np.full(len(d), np.nan); cut = np.full(len(d), np.nan)
for f in sorted(d.fold.unique()):
    te = d.fold.values == f; tr = ~te
    m = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()),
                  ("lr", LogisticRegression(max_iter=1000))]).fit(X[tr], yy[tr])
    c = np.percentile(m.predict_proba(X[tr])[:, 1], 90)   # 10% alert policy set on training part only
    p[te] = m.predict_proba(X[te])[:, 1]; cut[te] = c
    rows.append(dict(check=f"Refit: fold {f}", metric="cutoff", original=c_fold.loc[f, "cutoff"], recomputed=c,
                     match=np.isclose(c, c_fold.loc[f, "cutoff"], atol=1e-9)))
d["p_new"], d["cut_new"] = p, cut
mm = d.merge(oof[["cycle", "SEQN", "predicted_probability"]], on=["cycle", "SEQN"])
print("refit OOF prob max |recomputed - original|:", np.abs(mm.p_new - mm.predicted_probability).max())
fa = [roc_auc_score(g.fpg_ge126, g.p_new) for _, g in d.groupby("fold")]
compare("Refit: model", {**pooled(d.p_new > d.cut_new, yy), "mean_fold_auc": np.mean(fa)}, c_cmp.loc["Logistic regression"])

out = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print(out.to_string(index=False))
print(f"\n{out.match.sum()}/{len(out)} checks match")
out.to_csv(sys.argv[5], index=False)
