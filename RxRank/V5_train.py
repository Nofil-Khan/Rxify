"""RxRank V5 — baseline candidate reranker (training + validation).

Run from the RxRank project root, after V5_buildDataset.py:
    python V5_train_model.py

Optional one-time held-out evaluation after model development:
    python V5_train_model.py --evaluate-test

Dependencies: pandas, numpy, scikit-learn, pyarrow, joblib.
This is a ranking experiment, NOT a prescription-confirmation system.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = ["name_similarity", "full_name_similarity"]
CATEGORICAL_FEATURES = ["strength_status", "form_status"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "plausible_same_product_label"
PAIR_REQUIRED = {
    "query_id", "candidate_brand_id", "candidate_brand_name",
    "candidate_product_name", "scenario", "exact_source_label",
    "same_product_label", TARGET, *FEATURES,
}
QUERY_REQUIRED = {"query_id", "scenario", "query_text", "source_brand_id", "source_retrieved", "source_product_key"}


def load_split(data_dir: Path, name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    pair_path = data_dir / f"{name}_pairs.parquet"
    query_path = data_dir / f"{name}_queries.parquet"
    for path in (pair_path, query_path):
        if not path.is_file():
            raise FileNotFoundError(f"Missing {path}. Generate the V5 dataset first.")

    pairs = pd.read_parquet(pair_path)
    queries = pd.read_parquet(query_path)
    missing_pairs = PAIR_REQUIRED.difference(pairs.columns)
    missing_queries = QUERY_REQUIRED.difference(queries.columns)
    if missing_pairs or missing_queries:
        raise ValueError(f"Missing pair columns: {sorted(missing_pairs)}; query columns: {sorted(missing_queries)}")

    if queries["query_id"].duplicated().any():
        raise ValueError(f"Duplicate query_id in {name}_queries")
    if pairs.duplicated(["query_id", "candidate_brand_id"]).any():
        raise ValueError(f"Duplicate query/candidate in {name}_pairs")
    if not pairs["query_id"].isin(queries["query_id"]).all():
        raise ValueError(f"Candidate pairs without matching queries in {name}")
    if len(pairs) == 0:
        raise ValueError(f"No training pairs in split {name}")

    return pairs, queries


def check_split_integrity(split_to_queries: dict[str, pd.DataFrame]) -> None:
    names = list(split_to_queries)
    for i, name in enumerate(names):
        a = split_to_queries[name]
        a_ids = set(a["query_id"].astype(str))
        a_products = set(a["source_product_key"].dropna().astype(str))
        for other_name in names[i + 1:]:
            b = split_to_queries[other_name]
            if a_ids & set(b["query_id"].astype(str)):
                raise ValueError(f"Query ID leakage: {name} vs {other_name}")
            if a_products & set(b["source_product_key"].dropna().astype(str)):
                raise ValueError(f"Source product family leakage: {name} vs {other_name}")


def features(frame: pd.DataFrame) -> pd.DataFrame:
    """Use only candidate evidence available in a production ranking pipeline.

    Never use the synthetic ground truth, source IDs, scenario, or the
    generator-provided query_name_text as features.
    """
    x = frame[FEATURES].copy()
    for col in NUMERIC_FEATURES:
        x[col] = pd.to_numeric(x[col], errors="coerce").fillna(0.0)
    for col in CATEGORICAL_FEATURES:
        x[col] = x[col].astype("string").fillna("UNKNOWN").str.upper().astype(str)
    return x


def build_model(seed: int) -> Pipeline:
    preprocessing = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), NUMERIC_FEATURES),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )
    return Pipeline(steps=[
        ("preprocess", preprocessing),
        ("classifier", LogisticRegression(
            max_iter=2000, C=1.0, class_weight="balanced", random_state=seed,
        )),
    ])


def rank_candidates(pairs: pd.DataFrame, model: Pipeline) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Calculate ML ranks and the name-only RapidFuzz baseline ranks."""
    scored = pairs.copy()
    scored["ml_score"] = model.predict_proba(features(scored))[:, 1]
    scored["name_similarity"] = pd.to_numeric(scored["name_similarity"], errors="coerce").fillna(0.0)
    scored["full_name_similarity"] = pd.to_numeric(scored["full_name_similarity"], errors="coerce").fillna(0.0)

    # Stable deterministic tie-breaks. Do NOT use ground-truth labels to rank.
    keys = ["query_id", "candidate_brand_id"]
    ml = scored.sort_values(
        ["query_id", "ml_score", "name_similarity", "full_name_similarity", "candidate_brand_id"],
        ascending=[True, False, False, False, True], kind="mergesort"
    ).copy()
    ml["rank"] = ml.groupby("query_id", sort=False).cumcount() + 1

    baseline = scored.sort_values(
        ["query_id", "name_similarity", "full_name_similarity", "candidate_brand_id"],
        ascending=[True, False, False, True], kind="mergesort"
    ).copy()
    baseline["rank"] = baseline.groupby("query_id", sort=False).cumcount() + 1
    return ml, baseline


def query_metrics(ranked: pd.DataFrame, queries: pd.DataFrame, prefix: str) -> pd.DataFrame:
    """Evaluate within retrieved candidate pools, not as OOD detection.

    Hit@K is defined only if at least one heuristic plausible positive is
    present in retrieval. Queries without positives are reported separately.
    """
    groups = ranked.groupby("query_id", sort=False)
    records = []
    for query_id, group in groups:
        plausible = group[TARGET].astype(int).to_numpy() == 1
        exact = group["exact_source_label"].astype(int).to_numpy() == 1
        first = group.iloc[0]
        pos_count = int(plausible.sum())
        records.append({
            "query_id": query_id,
            f"{prefix}_top1_name": first["candidate_brand_name"],
            f"{prefix}_top1_product": first["candidate_product_name"],
            f"{prefix}_top1_score": float(first["ml_score"] if prefix == "ml" else first["name_similarity"]),
            f"{prefix}_n_plausible_retrieved": pos_count,
            f"{prefix}_plausible_hit1": bool(plausible[:1].any()) if pos_count else np.nan,
            f"{prefix}_plausible_hit3": bool(plausible[:3].any()) if pos_count else np.nan,
            f"{prefix}_plausible_hit5": bool(plausible[:5].any()) if pos_count else np.nan,
            f"{prefix}_plausible_recall5": (float(plausible[:5].sum()) / pos_count) if pos_count else np.nan,
            f"{prefix}_exact_source_top1": bool(exact[:1].any()) if exact.any() else np.nan,
        })
    result = pd.DataFrame.from_records(records)
    query_cols = ["query_id", "scenario", "query_text", "source_brand_id", "source_retrieved"]
    result = queries[query_cols].merge(result, on="query_id", how="left", validate="one_to_one")
    if result[f"{prefix}_top1_name"].isna().any():
        raise ValueError("At least one query has zero retrieved candidates. Handle those queries explicitly before evaluation.")
    return result


def metrics_by_scenario(merged: pd.DataFrame) -> pd.DataFrame:
    def rate(s: pd.Series) -> float:
        return float(s.dropna().astype(float).mean()) if s.notna().any() else float("nan")

    rows = []
    for scenario, group in merged.groupby("scenario", sort=True):
        rows.append({
            "scenario": scenario,
            "queries": len(group),
            "queries_with_plausible_candidates": int(group["ml_n_plausible_retrieved"].gt(0).sum()),
            "ml_plausible_hit1": rate(group["ml_plausible_hit1"]),
            "baseline_plausible_hit1": rate(group["baseline_plausible_hit1"]),
            "ml_plausible_hit3": rate(group["ml_plausible_hit3"]),
            "ml_plausible_hit5": rate(group["ml_plausible_hit5"]),
            "ml_plausible_recall5": rate(group["ml_plausible_recall5"]),
            "ml_exact_source_top1": rate(group["ml_exact_source_top1"]),
        })
    return pd.DataFrame(rows)


def evaluate(name: str, pairs: pd.DataFrame, queries: pd.DataFrame, model: Pipeline, reports_dir: Path) -> dict:
    ml, baseline = rank_candidates(pairs, model)
    ml_query = query_metrics(ml, queries, "ml")
    baseline_query = query_metrics(baseline, queries, "baseline")
    merged = ml_query.merge(
        baseline_query[["query_id", "baseline_top1_name", "baseline_top1_score",
                        "baseline_plausible_hit1", "baseline_plausible_hit3"]],
        on="query_id", how="inner", validate="one_to_one"
    )

    summary = {
        "split": name,
        "queries": len(merged),
        "candidate_pairs": len(pairs),
        "queries_with_plausible_candidates": int(merged["ml_n_plausible_retrieved"].gt(0).sum()),
        "queries_without_plausible_candidates": int(merged["ml_n_plausible_retrieved"].eq(0).sum()),
    }
    for col in ["ml_plausible_hit1", "baseline_plausible_hit1", "ml_plausible_hit3",
                "ml_plausible_hit5", "ml_plausible_recall5", "ml_exact_source_top1"]:
        nonmissing = merged[col].dropna()
        summary[col] = float(nonmissing.astype(float).mean()) if len(nonmissing) else None

    by_scenario = metrics_by_scenario(merged)
    merged.to_csv(reports_dir / f"{name}_query_predictions.csv", index=False)
    by_scenario.to_csv(reports_dir / f"{name}_by_scenario.csv", index=False)
    (reports_dir / f"{name}_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\n{name.upper()} — ranking results")
    print(f"Queries: {summary['queries']:,}; with >=1 plausible retrieved: "
          f"{summary['queries_with_plausible_candidates']:,}; without: "
          f"{summary['queries_without_plausible_candidates']:,}")
    for col in ["baseline_plausible_hit1", "ml_plausible_hit1", "ml_plausible_hit3",
                "ml_plausible_hit5", "ml_plausible_recall5", "ml_exact_source_top1"]:
        value = summary[col]
        print(f"  {col:27s}: {value:.2%}" if value is not None else f"  {col:27s}: N/A")
    print("\nBy scenario (accuracy conditional on a plausible candidate being retrieved):")
    print(by_scenario.to_string(index=False, formatters={
        c: (lambda v: "n/a" if pd.isna(v) else f"{v:.2%}")
        for c in by_scenario.columns if c not in {"scenario", "queries", "queries_with_plausible_candidates"}
    }))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Train RxRank V5 baseline ranking model")
    parser.add_argument("--data-dir", default="Artifacts/rxrank_v5/data")
    parser.add_argument("--output-dir", default="Artifacts/rxrank_v5")
    parser.add_argument("--evaluate-test", action="store_true",
                        help="Run held-out test evaluation; only after model/threshold choices are finalized")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data_dir, output_dir = Path(args.data_dir), Path(args.output_dir)
    model_dir, reports_dir = output_dir / "models", output_dir / "reports"
    model_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    print("Loading V5 training and validation data...")
    train_pairs, train_queries = load_split(data_dir, "train")
    val_pairs, val_queries = load_split(data_dir, "validation")
    check_split_integrity({"train": train_queries, "validation": val_queries})

    print(f"Train: {len(train_queries):,} queries / {len(train_pairs):,} candidate pairs")
    print(f"Validation: {len(val_queries):,} queries / {len(val_pairs):,} candidate pairs")
    y = pd.to_numeric(train_pairs[TARGET], errors="raise").astype(int)
    if not set(y.unique()).issubset({0, 1}) or y.nunique() < 2:
        raise ValueError("Training labels must contain both binary classes (0 and 1).")
    print(f"Target: {TARGET} | positive pair rate: {y.mean():.2%}")

    model = build_model(args.seed)
    model.fit(features(train_pairs), y)

    model_file = model_dir / "rxrank_v5_baseline.joblib"
    joblib.dump(model, model_file)
    print(f"\nSaved model: {model_file}")

    validation_summary = evaluate("validation", val_pairs, val_queries, model, reports_dir)
    metadata = {
        "version": "rxrank_v5_baseline_v1",
        "trained_utc": datetime.now(timezone.utc).isoformat(),
        "target": TARGET,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "algorithm": "balanced_logistic_regression",
        "training_pairs": int(len(train_pairs)),
        "validation_pairs": int(len(val_pairs)),
        "random_seed": args.seed,
        "validation_summary": validation_summary,
        "limitations": [
            "Target is a synthetic heuristic (same product + no known conflict), not verified clinical correctness.",
            "Scores are ranking evidence, not calibrated probabilities of drug identity or safety.",
            "Queries without retrieved plausible candidates are excluded from conditional Hit@K denominators and counted separately.",
            "This script trains ranking only; no single-suggestion, confidence threshold, or rejection decision layer.",
            "The V5 data generator used privileged synthetic name segmentation during retrieval, unlike a full OCR deployment pipeline.",
            "Held-out test results do not represent real prescription-OCR performance.",
        ],
    }
    if args.evaluate_test:
        print("\nLoading held-out TEST set (explicitly requested)...")
        test_pairs, test_queries = load_split(data_dir, "test")
        check_split_integrity({"train": train_queries, "validation": val_queries, "test": test_queries})
        metadata["test_summary"] = evaluate("test", test_pairs, test_queries, model, reports_dir)
    metadata_path = model_dir / "rxrank_v5_baseline_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Saved metadata: {metadata_path}")
    print("\nTraining complete. Review validation_by_scenario.csv before changing model decisions.")


if __name__ == "__main__":
    main()
