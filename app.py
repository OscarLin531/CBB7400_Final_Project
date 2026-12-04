"""CDS research prototype for considering additional FPG testing.

Inputs: HbA1c, age, BMI, sex, and eligibility answers.
Output: Estimated probability of same-visit FPG >=126 mg/dL and an alert.
Run: python -m streamlit run app.py
"""

from pathlib import Path

import joblib
import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="FPG Screening Support",
    page_icon="🩺",
    layout="centered",
)

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "outputs" / "role_c" / "cds_model.joblib"


@st.cache_resource
def load_model():
    """Load the saved pipeline and its matching alert cutoff."""
    bundle = joblib.load(MODEL_PATH)

    for key in ["pipeline", "cutoff", "features", "metadata"]:
        if key not in bundle:
            raise ValueError(f"Missing model component: {key}")

    expected_features = ["LBXGH", "RIDAGEYR", "BMXBMI", "female"]

    if list(bundle["features"]) != expected_features:
        raise ValueError("Unexpected model input fields.")

    if bundle["metadata"].get("threshold_operator") != ">":
        raise ValueError("Unexpected alert comparison rule.")

    cutoff = float(bundle["cutoff"])
    if not 0 <= cutoff <= 1:
        raise ValueError("Invalid saved alert cutoff.")

    return bundle


st.title("FPG Screening Support")
st.caption("CBB 7400 · Research CDS Prototype")

st.write(
    "For clinician review after an HbA1c result is available and before "
    "deciding whether to request additional fasting plasma glucose "
    "testing."
)

st.caption(
    "Intended population: adults aged ≥20 years who report no prior diabetes diagnosis, "
    "are not known to be pregnant, and have an available HbA1c result below 6.5%."
)


try:
    bundle = load_model()
except Exception as error:
    st.error("Model unavailable. No prediction can be calculated.")
    with st.expander("Error details"):
        st.code(str(error))
    st.stop()

pipeline = bundle["pipeline"]
cutoff = float(bundle["cutoff"])
features = bundle["features"]
metadata = bundle["metadata"]


st.subheader("Patient information")

left, right = st.columns(2)

with left:
    known_diabetes = st.selectbox(
        "Known diabetes?",
        ["Select an answer", "No", "Yes"],
    )

with right:
    sex = st.selectbox(
        "Sex",
        ["Select an answer", "Male", "Female"],
        help="Uses the recorded sex categories in the training data.",
    )

pregnancy = None

if sex == "Female":
    pregnancy = st.selectbox(
        "Currently pregnant?",
        ["Select an answer", "No", "Yes", "Unknown"],
        help="Known pregnancy is outside this model's intended population.",
    )

left, right = st.columns(2)

with left:
    hba1c = st.number_input(
        "HbA1c (%)",
        min_value=0.1,
        max_value=30.0,
        value=None,
        step=0.1,
        format="%.1f",
        placeholder="Enter HbA1c",
        help="LOINC 4548-4. HbA1c ≥6.5% is outside this model's scope.",
    )

    bmi = st.number_input(
        "BMI (kg/m²)",
        min_value=1.0,
        max_value=150.0,
        value=None,
        step=0.1,
        format="%.1f",
        placeholder="Enter BMI",
    )

with right:
    age = st.number_input(
        "Age (years)",
        min_value=0,
        max_value=120,
        value=None,
        step=1,
        placeholder="Enter age",
        help="Ages ≥80 are entered into the model as 80, representing 80+.",
    )

st.caption(
    "All fields are required. FPG is not entered because it is the "
    "laboratory result being estimated."
)

calculate = st.button(
    "Check FPG testing prompt",
    type="primary",
    use_container_width=True,
)


# Do not store predictions in session state. Changing an input reruns the
# page and removes the previous result until the button is clicked again.
if calculate:
    st.divider()
    st.subheader("Testing prompt")

    outside_scope = []

    if known_diabetes == "Yes":
        outside_scope.append("Known diabetes was reported.")

    if pregnancy == "Yes":
        outside_scope.append("Known pregnancy was reported.")

    if age is not None and age < 20:
        outside_scope.append("Age is below 20 years.")

    if hba1c is not None and hba1c >= 6.5:
        outside_scope.append("HbA1c is at least 6.5%.")

    missing = []

    if known_diabetes == "Select an answer":
        missing.append("known diabetes status")

    if sex == "Select an answer":
        missing.append("sex")

    if sex == "Female" and pregnancy == "Select an answer":
        missing.append("pregnancy status")

    if hba1c is None:
        missing.append("HbA1c")

    if age is None:
        missing.append("age")

    if bmi is None:
        missing.append("BMI")

    # A known exclusion is enough to stop prediction, even if other
    # fields have not yet been completed.
    if outside_scope:
        st.warning("Outside the scope of this model.")

        for reason in outside_scope:
            st.write(f"- {reason}")

        if hba1c is not None and hba1c >= 6.5:
            st.write(
                "HbA1c is in the diabetes range. Please follow the "
                "appropriate clinical evaluation and confirmation pathway."
            )
        else:
            st.write(
                "This model is intended for adults aged ≥20 years "
                "without known diabetes who are not known to be pregnant "
                "and have HbA1c below 6.5%."
            )

        st.caption("No model probability was calculated.")

    elif missing:
        st.warning("Insufficient information.")
        st.write(
            "Probability cannot be calculated. "
            "Please complete all required fields."
        )
        st.caption("Missing: " + ", ".join(missing) + ".")

    else:
        # Match the feature coding used to train the saved model.
        model_age = min(int(age), 80)
        female = 1 if sex == "Female" else 0

        inputs = pd.DataFrame(
            [{
                "LBXGH": float(hba1c),
                "RIDAGEYR": model_age,
                "BMXBMI": float(bmi),
                "female": female,
            }]
        )

        try:
            probabilities = pipeline.predict_proba(inputs[features])
            positive_index = list(pipeline.classes_).index(1)
            probability = float(probabilities[0, positive_index])

            if not 0 <= probability <= 1:
                raise ValueError("Invalid probability returned by the model.")

        except Exception as error:
            st.error(
                "Prediction unavailable. No probability or testing "
                "prompt could be generated."
            )
            with st.expander("Error details"):
                st.code(str(error))

        else:
            # Use full precision for the decision, before display rounding.
            alert = probability > cutoff

            # Present the action first, followed by the estimated probability.
            if alert:
                st.warning("Consider additional FPG testing")
                st.write(
                    "The predicted probability of FPG ≥126 mg/dL exceeds "
                    "the alert cutoff. Consider additional fasting plasma "
                    "glucose testing based on the clinical context."
                )
            else:
                st.info("No alert triggered")
                st.write(
                    "This result does not rule out abnormal glucose "
                    "levels or replace routine screening and "
                    "clinical judgment."
                )

            st.metric(
                "Model-estimated probability of FPG ≥126 mg/dL",
                f"{probability:.2%}",
            )

            if age >= 80:
                st.caption(
                    "The model used age 80, representing age 80 or older."
                )

            if pregnancy == "Unknown":
                st.caption(
                    "Pregnancy status is unknown. This does not establish "
                    "that the person is not pregnant."
                )

            with st.expander("Review inputs and alert rule"):
                review = pd.DataFrame(
                    {
                        "Input": ["HbA1c", "Age", "BMI", "Sex"],
                        "Value used": [
                            f"{hba1c:.1f}%",
                            "80+" if age >= 80 else str(int(age)),
                            f"{bmi:.1f} kg/m²",
                            sex,
                        ],
                    }
                )

                st.dataframe(
                    review,
                    hide_index=True,
                    use_container_width=True,
                )

                st.write(
                    f"Saved alert cutoff: **{cutoff:.4%}**. "
                    "An alert is triggered only when the unrounded "
                    "probability is strictly greater than this cutoff."
                )

            st.caption("Calibration has not been assessed.")

       
