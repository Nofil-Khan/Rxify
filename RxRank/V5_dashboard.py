"""RxRank V5 Lab — local Streamlit dashboard.

From the RxRank project root:
    pip install streamlit
    streamlit run V5_dashboard.py

Required existing files:
    Artifacts/datasets/catalog.parquet
    Artifacts/rxrank_v5/models/rxrank_v5_baseline.joblib
    Artifacts/rxrank_v5/data/validation_pairs.parquet
    Artifacts/rxrank_v5/data/validation_queries.parquet

This is a *research/testing interface*, not a medicine identification or
clinical recommendation system. Scores are uncalibrated heuristic-label
ranking evidence. Enter synthetic or fully de-identified examples only.
"""

from __future__ import annotations

import csv
import hashlib
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "Artifacts" / "rxrank_v5" / "data"
REPORTS = ROOT / "Artifacts" / "rxrank_v5" / "reports"
CATALOG = ROOT / "Artifacts" / "datasets" / "catalog.parquet"
MODEL = ROOT / "Artifacts" / "rxrank_v5" / "models" / "rxrank_v5_baseline.joblib"
FEATS = ["name_similarity", "full_name_similarity", "strength_status", "form_status"]

# Keep these parsing rules aligned with V5_buildDataset.py.
# Prevent 'l2.5 mg' from being incorrectly interpreted as '5 mg'.
MASS_RE = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s*(micrograms?|mcg|µg|μg|mg|g)\b", re.I
)
UNIT_MG = {
    "microgram": Decimal("0.001"), "micrograms": Decimal("0.001"),
    "mcg": Decimal("0.001"), "µg": Decimal("0.001"),
    "μg": Decimal("0.001"), "mg": Decimal("1"), "g": Decimal("1000"),
}
FORM_REGEX = [
    ("powder_for_injection", re.compile(r"\bpowder for (?:solution|suspension) for injection\b|\binj(?:ection)?\s+powder\b", re.I)),
    ("solution_for_injection", re.compile(r"\bsolution for injection\b", re.I)),
    ("eye_drops", re.compile(r"\beye\s+(?:drops?|gtts)\b", re.I)),
    ("tablet", re.compile(r"\b(?:tablets?|tabs?)\b", re.I)),
    ("capsule", re.compile(r"\b(?:capsules?|caps?)\b", re.I)),
    ("suspension", re.compile(r"\b(?:suspensions?|susp)\b", re.I)),
    ("syrup", re.compile(r"\b(?:syrups?|syp)\b", re.I)),
    ("cream", re.compile(r"\bcreams?\b", re.I)),
    ("ointment", re.compile(r"\bointments?\b", re.I)),
]
FORM_START = re.compile(
    r"\b(?:oral|film[ -]coated|prolonged[ -]release|gastro[ -]resistant|"
    r"dispersible|orodispersible|tablets?|tabs?|capsules?|caps?|"
    r"suspensions?|susp|syrups?|syp|eye\s+drops?|eye\s+gtts|"
    r"creams?|ointments?|solutions?|injections?)\b", re.I
)
# Used to cut off OCR-corrupted strengths when the numeric parser can't read them.
STRENGTH_SURFACE = re.compile(
    r"\s+[0-9OolI|SZBAGTg]+(?:\.[0-9OolI|SZBAGTg]+)?\s*"
    r"(?:micrograms?|mcg|µg|μg|mg|g)\b", re.I
)


def clean(value):
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text if text and text.casefold() not in {"none", "null", "nan", "<na>"} else None


def strength_key(value):
    text = clean(value)
    if text is None:
        return None
    try:
        number = Decimal(text)
        return str(number.normalize()) if number.is_finite() else None
    except InvalidOperation:
        return None


def observed_strength(text):
    matches = list(MASS_RE.finditer(text))
    if len(matches) != 1:
        return None
    match = matches[0]
    if re.match(r"\s*/", text[match.end():]):
        return None
    number = Decimal(match.group(1)) * UNIT_MG[match.group(2).casefold()]
    return str(number.normalize())


def observed_form(text):
    for label, pattern in FORM_REGEX:
        if pattern.search(text):
            return label
    return None


def comparison(left, right):
    if clean(left) is None or clean(right) is None:
        return "UNKNOWN"
    return "MATCH" if left == right else "CONFLICT"


def extract_product_name(raw):
    """Heuristic, not a production OCR parser. User can override it in the UI."""
    text = re.sub(r"\s+", " ", raw.strip())
    text = re.sub(r"^(?:tab(?:let)?|cap(?:sule)?|syp|syrup|inj)\.?\s+", "", text, flags=re.I)
    boundaries = [m.start() for m in (MASS_RE.search(text), STRENGTH_SURFACE.search(text), FORM_START.search(text)) if m]
    if boundaries:
        text = text[:min(boundaries)]
    return text.strip(" ,;:-")


def model_features(frame):
    result = frame[FEATS].copy()
    for col in FEATS[:2]:
        result[col] = pd.to_numeric(result[col], errors="coerce").fillna(0.0)
    for col in FEATS[2:]:
        result[col] = result[col].astype("string").fillna("UNKNOWN").str.upper().astype(str)
    return result


@st.cache_resource(show_spinner="Loading RxRank model...")
def load_model(path, modified_ns):
    # Only load a joblib file that you created locally yourself.
    return joblib.load(path)


@st.cache_resource(show_spinner="Indexing the medicine catalog...")
def load_catalog_index(path, modified_ns):
    required = ["brand_id", "brand_name", "product_name", "generic_id", "normalized_strength", "normalized_form"]
    catalog = pd.read_parquet(path, columns=required)
    for col in required:
        catalog[col] = catalog[col].map(clean)
    catalog = catalog.dropna(subset=["brand_id", "brand_name", "product_name", "generic_id"]).copy()
    catalog = catalog[catalog["product_name"].str.len() >= 3]
    catalog = catalog.drop_duplicates("brand_id")
    catalog["product_key"] = catalog["product_name"].str.casefold()
    catalog["strength_key"] = catalog["normalized_strength"].map(strength_key)
    catalog["form_key"] = catalog["normalized_form"]
    family_rows = {key: group.to_dict("records") for key, group in catalog.groupby("product_key", sort=False)}
    id_to_name = dict(zip(catalog["brand_id"], catalog["brand_name"]))
    return list(family_rows), family_rows, id_to_name


def get_ranked_candidates(raw, name_text, top_families, model, choices, family_rows):
    """Recreate V5 inference features without using synthetic source labels."""
    observed_s = observed_strength(raw)
    observed_f = observed_form(raw)
    matches = process.extract(name_text.casefold(), choices, scorer=fuzz.ratio, limit=top_families)
    rows = []
    for product_key, fuzzy_score, _ in matches:
        for cand in family_rows[product_key]:
            rows.append({
                "candidate_brand_id": cand["brand_id"],
                "candidate_brand_name": cand["brand_name"],
                "candidate_product_name": cand["product_name"],
                "candidate_generic_id": cand["generic_id"],
                "product_key": product_key,
                "strength_mg": cand["strength_key"],
                "form": cand["form_key"],
                "name_similarity": fuzzy_score / 100.0,
                "full_name_similarity": fuzz.ratio(raw.casefold(), cand["brand_name"].casefold()) / 100.0,
                "strength_status": comparison(observed_s, cand["strength_key"]),
                "form_status": comparison(observed_f, cand["form_key"]),
            })
    if not rows:
        return pd.DataFrame(), observed_s, observed_f
    frame = pd.DataFrame(rows)
    frame["ml_score"] = model.predict_proba(model_features(frame))[:, 1]
    frame = frame.sort_values(
        ["ml_score", "name_similarity", "full_name_similarity", "candidate_brand_id"],
        ascending=[False, False, False, True], kind="mergesort"
    ).reset_index(drop=True)
    frame.insert(0, "rank", np.arange(1, len(frame) + 1))
    return frame, observed_s, observed_f


@st.cache_data(show_spinner="Scoring validation examples...")
def load_validation(data_path, pair_ns, query_ns, model_ns, _model):
    pair_path = Path(data_path) / "validation_pairs.parquet"
    query_path = Path(data_path) / "validation_queries.parquet"
    pairs = pd.read_parquet(pair_path)
    queries = pd.read_parquet(query_path)
    pairs["ml_score"] = _model.predict_proba(model_features(pairs))[:, 1]
    pairs = pairs.sort_values(
        ["query_id", "ml_score", "name_similarity", "full_name_similarity", "candidate_brand_id"],
        ascending=[True, False, False, False, True], kind="mergesort"
    ).copy()
    pairs["rank"] = pairs.groupby("query_id", sort=False).cumcount() + 1
    pairs["plausible_same_product_label"] = pairs["plausible_same_product_label"].astype(int)
    totals = pairs.groupby("query_id")["plausible_same_product_label"].sum().rename("plausible_retrieved")
    first = pairs[pairs["rank"] == 1][["query_id", "candidate_brand_name", "candidate_brand_id", "plausible_same_product_label", "ml_score"]].rename(
        columns={"plausible_same_product_label": "top1_plausible", "candidate_brand_name": "top1_name"}
    )
    overview = queries.merge(totals, on="query_id", how="left", validate="one_to_one").merge(
        first, on="query_id", how="left", validate="one_to_one"
    )
    overview["plausible_retrieved"] = overview["plausible_retrieved"].fillna(0).astype(int)
    overview["retrieval_miss"] = overview["plausible_retrieved"].eq(0)
    overview["ranking_miss"] = overview["plausible_retrieved"].gt(0) & overview["top1_plausible"].eq(0)
    return pairs, overview


def show_candidate_table(frame, *, labels=False, height=360):
    cols = ["rank", "candidate_brand_name", "candidate_product_name", "strength_mg", "form", "ml_score", "name_similarity", "strength_status", "form_status"]
    if labels:
        cols += ["plausible_same_product_label", "exact_source_label"]
    available = [col for col in cols if col in frame]
    show = frame[available].copy()
    show.rename(columns={
        "candidate_brand_name": "Medicine candidate",
        "candidate_product_name": "Product",
        "strength_mg": "Strength (mg)",
        "form": "Form",
        "ml_score": "V5 score",
        "name_similarity": "Name similarity",
        "strength_status": "Strength evidence",
        "form_status": "Form evidence",
        "plausible_same_product_label": "Heuristic plausible",
        "exact_source_label": "Exact source",
    }, inplace=True)
    st.dataframe(show, use_container_width=True, hide_index=True, height=height,
        column_config={
            "V5 score": st.column_config.NumberColumn(format="%.3f"),
            "Name similarity": st.column_config.NumberColumn(format="%.3f"),
        })


st.set_page_config(page_title="RxRank V5 — Testing Lab", page_icon="🧪", layout="wide")
st.title("🧪 RxRank V5 · Testing Lab")
st.caption("Local research dashboard · Ranked candidates are not verified prescriptions or clinical recommendations")

missing = [p for p in [CATALOG, MODEL] if not p.is_file()]
if missing:
    st.error("Missing required files. Run the dashboard from your RxRank project, with these artifacts in place:")
    st.code("\n".join(str(p) for p in missing))
    st.stop()

model = load_model(str(MODEL), MODEL.stat().st_mtime_ns)
choices, families, id_to_name = load_catalog_index(str(CATALOG), CATALOG.stat().st_mtime_ns)

tab_live, tab_validation, tab_notes = st.tabs(["🔎 Try a query", "📊 Validation explorer", "ℹ️ How to interpret scores"])

with tab_live:
    st.subheader("Type an OCR-like medicine query")
    st.info("Use synthetic or fully de-identified text. This does not read images or run Gemini OCR; it tests the V5 retriever and reranker.")
    raw = st.text_input("OCR text", value="Moxystat 500 mg oral capsule", help="Examples: 'Rosu', 'AzithraI 5O0 mg tab', 'Moxystat 250 mg oral capsule'")
    auto_name = extract_product_name(raw) if raw.strip() else ""
    override_name = st.text_input("Override product name for retrieval (optional)", placeholder=f"Auto-extracted: {auto_name or '—'}")
    name_text = override_name.strip() or auto_name
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        k = st.slider("Retrieve top product families", min_value=5, max_value=50, value=10, step=5)
    with c2:
        hide_conflicts = st.checkbox("Hide detected conflicts", value=True)
    with c3:
        margin_threshold = st.slider("Experimental rival score margin", 0.0, 0.30, 0.05, 0.01)

    if raw.strip() and name_text:
        st.caption(f"Name searched: **{name_text}** · Catalog contains **{len(choices):,} product names**")
        ranked, observed_s, observed_f = get_ranked_candidates(raw, name_text, k, model, choices, families)
        if ranked.empty:
            st.warning("No candidate returned.")
        else:
            compatible = ranked[
                ranked["strength_status"].ne("CONFLICT") & ranked["form_status"].ne("CONFLICT")
            ].copy()
            shown = compatible if hide_conflicts else ranked
            if hide_conflicts and compatible.empty:
                st.warning("Every retrieved candidate conflicts with a recognized attribute. Showing all candidates for debugging.")
                shown = ranked

            m1, m2, m3 = st.columns(3)
            m1.metric("Candidates retrieved", len(ranked))
            m2.metric("Without detected conflicts", len(compatible))
            m3.metric("Recognized attributes", f"{int(observed_s is not None) + int(observed_f is not None)}/2")
            st.caption(f"Observed strength: **{observed_s or 'UNKNOWN'} mg** · Observed form: **{observed_f or 'UNKNOWN'}**")

            # Compare distinct product names, not individual formulations.
            rivals = compatible if not compatible.empty else ranked
            leading_products = rivals.drop_duplicates("product_key").head(5)
            if not leading_products.empty:
                lead = leading_products.iloc[0]
                second = leading_products.iloc[1] if len(leading_products) > 1 else None
                gap = float(lead["ml_score"] - second["ml_score"]) if second is not None else None
                if observed_s is None or observed_f is None:
                    st.warning("**Incomplete/uncertain attributes:** preserve plausible formulations. Do not force a single medicine.")
                elif gap is not None and gap <= margin_threshold:
                    st.info(f"**Close product competition:** top two product scores differ by {gap:.3f} ≤ {margin_threshold:.2f}. Review alternatives.")
                elif gap is not None:
                    st.info(f"**Leading product:** {lead['candidate_product_name']} · rival gap {gap:.3f}. A large gap is *not* proof of correctness.")
                else:
                    st.info("Only one retrieved product family survived filtering. This does not establish that it is correct.")

            st.markdown("#### Ranked formulation candidates")
            show_candidate_table(shown.head(100), height=420)

            st.markdown("#### Strongest competing product families")
            show_candidate_table(leading_products.head(5), height=235)
            with st.expander("Debug: inspect all retrieved candidates and feature scores"):
                show_candidate_table(ranked, height=420)

            st.markdown("#### Record a manual review (optional)")
            st.caption("For research feedback only. Never enter patient names or identifying details. The raw query is not stored.")
            candidate_labels = {
                f"{r.candidate_brand_name} | ID {r.candidate_brand_id}": r.candidate_brand_id
                for r in ranked.head(60).itertuples(index=False)
            }
            verified = st.selectbox("Which medicine was actually confirmed?", ["Not sure (don't save)", "None of the displayed top 60"] + list(candidate_labels))
            consent = st.checkbox("This is synthetic/de-identified data; save anonymous feedback locally", value=False)
            if st.button("Save review", disabled=not consent or verified == "Not sure (don't save)"):
                top = ranked.iloc[0]
                chosen_id = candidate_labels.get(verified)
                REPORTS.mkdir(parents=True, exist_ok=True)
                path = REPORTS / "manual_reviews.csv"
                record = {
                    "reviewed_utc": datetime.now(timezone.utc).isoformat(),
                    "query_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    "model_top_brand_id": top["candidate_brand_id"],
                    "selected_brand_id": chosen_id or "NONE_OF_TOP_60",
                    "model_top_confirmed": int(chosen_id == top["candidate_brand_id"]),
                    "retrieval_families": k,
                    "model_version": "rxrank_v5_baseline",
                }
                with path.open("a", newline="", encoding="utf-8") as file:
                    writer = csv.DictWriter(file, fieldnames=list(record))
                    if file.tell() == 0:
                        writer.writeheader()
                    writer.writerow(record)
                st.success(f"Feedback saved locally to {path.relative_to(ROOT)}. Raw query was not saved.")
    else:
        st.warning("Enter a medicine query or a product-name override.")

with tab_validation:
    st.subheader("Explore your saved synthetic validation split")
    validation_pair_path = DATA / "validation_pairs.parquet"
    validation_query_path = DATA / "validation_queries.parquet"
    if not validation_pair_path.is_file() or not validation_query_path.is_file():
        st.error("Validation Parquet files are missing. Run V5_buildDataset.py.")
    else:
        val_pairs, overview = load_validation(str(DATA), validation_pair_path.stat().st_mtime_ns,
                                               validation_query_path.stat().st_mtime_ns, MODEL.stat().st_mtime_ns, model)
        positive = overview[overview["plausible_retrieved"] > 0]
        hit1 = float(positive["top1_plausible"].astype(float).mean()) if len(positive) else 0.0
        all_hit1 = float(overview["top1_plausible"].fillna(0).astype(float).mean())
        a, b, c, d = st.columns(4)
        a.metric("Validation queries", len(overview))
        b.metric("Conditional plausible Hit@1", f"{hit1:.2%}")
        c.metric("Hit@1 across all queries", f"{all_hit1:.2%}")
        d.metric("No plausible candidate", int(overview["retrieval_miss"].sum()))
        st.caption("'Plausible' refers to a *synthetic heuristic label*, not verified medical correctness. Out-of-catalog examples contribute to the 'no plausible candidate' count.")

        scenario_stats = overview.groupby("scenario", as_index=False).agg(
            queries=("query_id", "size"),
            retrieval_misses=("retrieval_miss", "sum"),
            ranking_misses=("ranking_miss", "sum"),
        )
        st.markdown("#### Where the failures occur")
        st.dataframe(scenario_stats, hide_index=True, use_container_width=True)

        col_a, col_b = st.columns(2)
        with col_a:
            scenario = st.selectbox("Scenario", ["All"] + sorted(overview["scenario"].dropna().unique().tolist()))
        with col_b:
            failure = st.selectbox("Show", ["All examples", "Retrieval misses", "Ranking misses", "Either kind of failure"])
        filtered = overview.copy()
        if scenario != "All":
            filtered = filtered[filtered["scenario"] == scenario]
        if failure == "Retrieval misses":
            filtered = filtered[filtered["retrieval_miss"]]
        elif failure == "Ranking misses":
            filtered = filtered[filtered["ranking_miss"]]
        elif failure == "Either kind of failure":
            filtered = filtered[filtered["retrieval_miss"] | filtered["ranking_miss"]]
        st.caption(f"{len(filtered)} matching validation examples")
        if not filtered.empty:
            options = filtered["query_id"].tolist()
            names = dict(zip(filtered["query_id"], filtered["query_text"]))
            qid = st.selectbox("Choose a query", options, format_func=lambda q: f"{q} · {str(names[q])[:75]}")
            item = filtered.loc[filtered["query_id"] == qid].iloc[0]
            st.markdown(f"**Synthetic OCR query:** `{item['query_text']}`")
            st.caption(f"Scenario: {item['scenario']} · Source ID: {item['source_brand_id']} · Known source: {id_to_name.get(str(item['source_brand_id']), 'not in catalog / out-of-catalog')}")
            if item["retrieval_miss"]:
                st.warning("No heuristically plausible candidate is present in this retrieved pool.")
            elif item["ranking_miss"]:
                st.warning("A plausible candidate was retrieved, but V5 did not rank one first.")
            else:
                st.success("V5 placed a heuristically plausible candidate first.")
            example_pairs = val_pairs[val_pairs["query_id"] == qid]
            show_candidate_table(example_pairs.head(40), labels=True, height=450)
            with st.expander("Full validation pair data"):
                st.dataframe(example_pairs, hide_index=True, use_container_width=True)

with tab_notes:
    st.markdown("""
    ### What this dashboard is testing

    **Try a query** runs RapidFuzz on the existing catalog (top product families), expands
    their formulations, calculates the same four features used in V5 training, and obtains
    the saved model's score. No training happens here.

    **Validation explorer** scores only the existing **validation** split, so you can inspect
    synthetic examples where retrieval or ranking failed. It does **not** evaluate the held-out test set.

    **Important limitations**

    - V5 was trained on `plausible_same_product_label`: a heuristic, not verified clinical truth.
    - Scores are **not calibrated probabilities** of medicine identity or safety.
    - The live name extraction is a simple heuristic. Verify or override its product-name guess.
    - Missing/unsupported strength or form is **UNKNOWN**, not a match. Form categories are coarse.
    - An apparent score gap does not prove the highest candidate is correct. The 0.05 threshold is only a visual experiment.
    - Real Gemini OCR / handwriting performance still requires an independently verified dataset.
    - The app doesn't read prescriptions, verify diagnoses, prescribe treatment, or establish medicine equivalence.
    - Keep this dashboard local. Check CDCI dataset licensing before distributing its contents.
    """)
