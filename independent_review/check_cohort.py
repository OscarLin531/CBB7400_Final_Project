"""Independently rebuild the modeling cohort from base NHANES variables
in master_v0.1.csv (without using cohort_b / fpg_harmonized), and compare with the shared modeling export."""
import sys, hashlib, pandas as pd, numpy as np
master_path, model_path = sys.argv[1], sys.argv[2]
print("master sha256:", hashlib.sha256(open(master_path,'rb').read()).hexdigest())
m = pd.read_csv(master_path, low_memory=False)

# My own FPG harmonization: CDC recommends Y = 1.023*X - 0.5108 to align 2013-14 with 2015-16 onward
fpg = m.LBXGLU.astype(float).copy()
old = m.cycle.eq("2013-2014")
fpg[old] = 1.023 * m.LBXGLU[old] - 0.5108

e = (
    (m.RIDAGEYR >= 20) &
    (m.DIQ010 == 2) &                       # explicitly answered "no" to prior diabetes
    (m.RIDEXPRG != 1) &                     # not known pregnant
    (m.RIDSTATR == 2) &                     # completed MEC exam
    (m.LBXGH > 0) & np.isfinite(m.LBXGH) &
    (fpg > 0) & np.isfinite(fpg) &
    (m.WTMEC2YR > 0) &                      # MEC exam weight > 0
    m.SDMVSTRA.notna() & m.SDMVPSU.notna() &  # survey design variables present
    (m.WTSAF2YR > 0)                        # fasting-subsample weight > 0
)
print("my cohort B:", e.sum(), "| cohort_b column:", m.cohort_b.sum(), "| agree row-wise:", (e == m.cohort_b).all())
mine = m[e & (m.LBXGH < 6.5)].copy()
mine["fpg_mine"] = fpg[mine.index]
mine["y_mine"] = (mine.fpg_mine >= 126).astype(int)
print("HbA1c >= 6.5 excluded:", (e & (m.LBXGH >= 6.5)).sum())
print("my modeling n =", len(mine), "positives =", mine.y_mine.sum(), "missing BMI =", mine.BMXBMI.isna().sum())

a = pd.read_csv(model_path)
k = ["cycle", "SEQN"]
j = mine.merge(a, on=k, how="outer", suffixes=("_m", "_a"), indicator=True)
print("merge:", j._merge.value_counts().to_dict())
for c in ["LBXGH", "RIDAGEYR", "BMXBMI", "RIAGENDR"]:
    same = np.isclose(j[c+"_m"], j[c+"_a"], equal_nan=True).all()
    print(f"  {c} identical: {same}")
print("  FPG max abs diff:", np.abs(j.fpg_mine - j.fpg_harmonized_a).max())
print("  label identical:", (j.y_mine == j.fpg_ge126).all())
print("  rows with FPG within 0.5 of 126 (borderline):", (np.abs(j.fpg_mine-126)<0.5).sum())
print("Rule HbA1c>=6.0:", end=" ")
r = j.LBXGH_a >= 6.0; y = j.fpg_ge126 == 1
print(f"alerts={r.sum()} TP={(r&y).sum()} sens={(r&y).sum()/y.sum():.4f} spec={(~r&~y).sum()/(~y).sum():.4f} ppv={(r&y).sum()/r.sum():.4f}")
print("Leakage check — columns in export:", list(a.columns))
print("Spot check 5 random rows:"); print(j.sample(5, random_state=1)[k+["LBXGH_a","fpg_mine","fpg_harmonized_a","fpg_ge126"]].to_string(index=False))
