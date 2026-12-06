"""Run the pre-written CDS page test plan against app.py using Streamlit's headless AppTest.
Expected probabilities are recomputed here from the saved bundle, independently of app.py."""
import sys, joblib, pandas as pd
from streamlit.testing.v1 import AppTest

APP, BUNDLE = sys.argv[1], sys.argv[2]
b = joblib.load(BUNDLE); cut = b["cutoff"]; pipe = b["pipeline"]
def expected_p(h, a, bmi, sex):
    x = pd.DataFrame([[h, min(a, 80), bmi, 1 if sex == "F" else 0]], columns=b["features"])
    return pipe.predict_proba(x)[0, 1]

def run(h=None, a=None, bmi=None, sex=None, dm="No", preg="No"):
    at = AppTest.from_file(APP, default_timeout=30).run()
    sb = {w.label: w for w in at.selectbox}
    if dm is not None: sb["Known diabetes?"].select(dm)
    if sex is not None: sb["Sex"].select({"M": "Male", "F": "Female"}[sex])
    at.run()
    if sex == "F" and preg is not None:
        {w.label: w for w in at.selectbox}["Currently pregnant?"].select(preg); at.run()
    ni = {w.label: w for w in at.number_input}
    for lab, v in [("HbA1c (%)", h), ("Age (years)", a), ("BMI (kg/m²)", bmi)]:
        if v is not None: ni[lab].set_value(v)
    at.run(); at.button[0].click().run()
    text = " | ".join(str(e.value) for kind in ["warning", "info", "error", "markdown", "caption", "success"]
                      for e in getattr(at, kind))
    prob = at.metric[0].value if len(at.metric) else None
    return at, text, prob

results = []
def record(tid, inp, expected, actual, ok, note=""):
    results.append(dict(id=tid, input=inp, expected=expected, actual=actual, passed=ok, note=note))
    print(f"{tid:5s} {'PASS' if ok else 'FAIL'}  {actual}  {note}")

def prob_case(tid, h, a, bmi, sex, preg="No"):
    ep = expected_p(h, a, bmi, sex); ealert = ep > cut
    at, text, prob = run(h, a, bmi, sex, preg=preg)
    alert_shown = "Consider additional FPG testing" in text
    noalert_shown = "No alert triggered" in text
    ok = prob == f"{ep:.2%}" and alert_shown == ealert and noalert_shown == (not ealert)
    record(tid, f"{h}, {a}, {bmi}, {sex}", f"p={ep:.2%}, alert={ealert}",
           f"p={prob}, alert={alert_shown}", ok)
    return text

def msg_case(tid, inp, kwargs, must, mustnot=("Model-estimated",)):
    at, text, prob = run(**kwargs)
    ok = all(m in text for m in must) and prob is None
    record(tid, inp, " + ".join(must) + "; no probability", f"prob={prob}; text: {text[:110]}", ok)

prob_case("T01", 6.3, 65, 35, "M")
t02 = prob_case("T02", 5.2, 30, 22, "F")
record("T02b", "T02 text", "no word 'normal'", "'normal' found" if "normal " in t02.lower().replace("abnormal","") else "not found",
       "normal " not in t02.lower().replace("abnormal", ""))
msg_case("T03", "5.8, 50, blank BMI, M", dict(h=5.8, a=50, bmi=None, sex="M"), ["Insufficient information"])
msg_case("T04", "6.5, 50, 28, F", dict(h=6.5, a=50, bmi=28, sex="F"), ["Outside the scope", "HbA1c is in the diabetes range"])
prob_case("T05", 6.4, 50, 28, "F")
prob_case("T06a", 5.8, 80, 27, "M")
t6 = prob_case("T06b", 5.8, 85, 27, "M")
record("T06c", "age 85 caption", "states model used age 80", "shown" if "used age 80" in t6 else "missing", "used age 80" in t6)
msg_case("T07", "5.8, 19, 27, M", dict(h=5.8, a=19, bmi=27, sex="M"), ["Outside the scope", "Age is below 20"])
prob_case("T08a", 5.9, 50, 32.5, "M")
prob_case("T08b", 5.9, 50, 32.6, "M")
prob_case("T09a", 5.9, 55, 30, "M")
prob_case("T09b", 5.9, 55, 30, "F")
msg_case("T10", "6.7, 50, 28, F", dict(h=6.7, a=50, bmi=28, sex="F"), ["Outside the scope"])

# T11 invalid values: widget min/max should block them.
# PASS only when the app runs without error and the field stays empty (value rejected).
# Any app exception, missing widget, or accepted value counts as FAIL.
for lab, v in [("BMI (kg/m²)", -5.0), ("HbA1c (%)", 0.0)]:
    at = AppTest.from_file(APP, default_timeout=30).run()
    widgets = {w.label: w for w in at.number_input}
    if lab not in widgets:
        record("T11", f"{lab} = {v}", "rejected (field stays empty)", "widget not found", False); continue
    try:
        widgets[lab].set_value(v); at.run()
    except Exception as e:
        record("T11", f"{lab} = {v}", "rejected (field stays empty)", f"test error: {type(e).__name__}", False); continue
    if at.exception:
        record("T11", f"{lab} = {v}", "rejected (field stays empty)", "app raised an exception", False); continue
    value = {w.label: w for w in at.number_input}[lab].value
    record("T11", f"{lab} = {v}", "rejected (field stays empty)",
           "rejected" if value is None else f"accepted value {value}", value is None)

# T12 static labelling on a valid result page
at, text, prob = run(5.2, 30, 22, "F")
full = text + " | " + " | ".join(str(e.value) for e in at.title) + " | " + " | ".join(str(w.help) for w in at.number_input)
visible = text + " | " + " | ".join(str(e.value) for e in at.title)
for item, key, where in [("'not for clinical use' disclaimer", "not for clinical use", visible),
                         ("calibration footer", "calibration", visible),
                         ("LOINC 4548-4 visible on page", "4548-4", visible),
                         ("model version shown", "version", visible.lower())]:
    found = key.lower() in where.lower()
    note = "only in a hover tooltip" if (not found and key.lower() in full.lower()) else ""
    record("T12", item, "shown", "shown" if found else "missing", found, note)

msg_case("T14a", "known diabetes = Yes", dict(h=5.5, a=50, bmi=27, sex="M", dm="Yes"), ["Outside the scope", "Known diabetes"])
msg_case("T14b", "pregnant = Yes", dict(h=5.5, a=30, bmi=27, sex="F", preg="Yes"), ["Outside the scope", "Known pregnancy"])
t = prob_case("T14c", 5.5, 30, 27, "F", preg="Unknown")
record("T14d", "pregnancy Unknown caption", "caveat shown", "shown" if "Pregnancy status is unknown" in t else "missing",
       "Pregnancy status is unknown" in t)

df = pd.DataFrame(results); df.to_csv(sys.argv[3], index=False)
print(f"\n{df.passed.sum()}/{len(df)} checks passed")
