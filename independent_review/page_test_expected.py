"""Compute expected model outputs for page test cases BEFORE the page exists.
Expected probabilities come from the saved model bundle (outputs/role_c/cds_model.joblib)."""
import sys, joblib, numpy as np, pandas as pd
b = joblib.load(sys.argv[1]); cut = b["cutoff"]; pipe = b["pipeline"]
def p(hba1c, age, bmi, sex):
    x = pd.DataFrame([[hba1c, min(age, 80), bmi, 1 if sex == "F" else 0]], columns=b["features"])
    return pipe.predict_proba(x)[0, 1]
cases = [("T01 typical high", 6.3, 65, 35, "M"), ("T02 typical low", 5.2, 30, 22, "F"),
         ("T05 HbA1c 6.4 (top of scope)", 6.4, 50, 28, "F"), ("T06a age 80", 5.8, 80, 27, "M"),
         ("T06b age 85 -> treated as 80", 5.8, 85, 27, "M"),
         ("T09a sex check: male", 5.9, 55, 30, "M"), ("T09b sex check: female", 5.9, 55, 30, "F")]
print(f"cutoff = {cut!r} (alert if p > cutoff)")
for name, *x in cases:
    pr = p(*x); print(f"{name:32s} HbA1c={x[0]} age={x[1]} BMI={x[2]} sex={x[3]}  p={pr:.6f}  alert={pr > cut}")
# boundary pair: scan BMI for fixed HbA1c/age/sex to straddle the cutoff
grid = np.round(np.arange(15, 60, 0.1), 1)
ps = np.array([p(5.9, 50, g, "M") for g in grid])
i = np.where(ps > cut)[0][0]
print(f"T08a just below: HbA1c=5.9 age=50 sex=M BMI={grid[i-1]}  p={ps[i-1]:.6f} alert={ps[i-1] > cut}")
print(f"T08b just above: HbA1c=5.9 age=50 sex=M BMI={grid[i]}  p={ps[i]:.6f} alert={ps[i] > cut}")
